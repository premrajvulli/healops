"""Small, inspectable incident workflow. Only the policy can grant a simulated action."""

import json
from http.client import HTTPConnection, HTTPException
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

# Only these invented target/signal combinations have a policy in this exercise.
INVENTORY = {
    "search-api": "container_unhealthy",
    "catalog": "container_unhealthy",
    "daily-load": "airflow_failed",
    "risk-score": "data_drift",
}
RUNBOOKS = {
    "container_unhealthy": (
        "RB-01",
        "Inspect probe failures and the most recent release.",
    ),
    "airflow_failed": (
        "RB-02",
        "Check for partial writes and duplicate effects before retry.",
    ),
    "data_drift": (
        "RB-03",
        "Inspect missing features and compare score distributions.",
    ),
    "unknown": ("NONE", "Ask the service owner to classify this signal."),
}


class State(TypedDict, total=False):
    event: str
    kind: str
    target: str
    evidence: str
    now: int
    healthy: bool
    signal: str
    book: str
    hint: str
    diagnosis: str
    status: str
    summary: str


def evidence(s):
    # Ignore free-form logs when selecting tools. They can contain untrusted instructions.
    expected = INVENTORY.get(s["target"])
    return {"signal": expected if expected and expected == s["kind"] else "unknown"}


def memory(s):
    # A tiny exact-match catalog lets us test retrieval without a vector database.
    book, hint = RUNBOOKS[s["signal"]]
    return {"book": book, "hint": hint}


def local_model(signal, hint):
    """Optional fixed loopback adapter. No event IDs, targets, secrets or raw logs."""
    body = {
        "model": "Qwen/Qwen3-8B",
        "messages": [
            {
                "role": "system",
                "content": "Give one diagnostic hypothesis. Return plain text, no actions.",
            },
            {"role": "user", "content": signal + " " + hint},
        ],
        "temperature": 0,
        "max_tokens": 100,
    }
    client = HTTPConnection("127.0.0.1", 8000, timeout=12)
    try:
        client.request(
            "POST",
            "/v1/chat/completions",
            json.dumps(body),
            {"Content-Type": "application/json"},
        )
        response = client.getresponse()
        if response.status != 200:
            raise ValueError("Model unavailable")
        return json.loads(response.read(16384))["choices"][0]["message"]["content"]
    finally:
        client.close()


def workflow(store, advisor=None, clock=None):
    def timestamp(s):
        return clock() if clock is not None else s["now"]

    def diagnose(s):
        if advisor is None:
            return {"diagnosis": s["hint"]}
        try:
            text = advisor(s["signal"], s["hint"])
            if not isinstance(text, str) or not text.strip():
                raise ValueError("Invalid model output")
            # Plain text is explanatory only. Never dispatch instructions from this field.
            return {"diagnosis": " ".join(text.split())[:240]}
        except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError):
            return {"diagnosis": s["hint"]}

    def policy(s):
        status = store.detect(
            s["event"], s["signal"], s["target"], s["evidence"], timestamp(s)
        )
        return {"status": status}

    def review(s):
        # LangGraph re-enters this node on resume. Keep side effects after interrupt().
        answer = interrupt(
            {
                "id": s["event"],
                "target": s["target"],
                "request": "retry",
                "check": s["hint"],
                "expires": store.get(s["event"])["deadline"],
            }
        )
        if not isinstance(answer, dict) or answer.get("event") != s["event"]:
            raise ValueError("Decision for the wrong alert")
        return {
            "status": store.decide(
                s["event"], answer.get("actor"), answer.get("allow"), timestamp(s)
            )
        }

    def recover(s):
        return {"status": store.execute(s["event"], timestamp(s), healthy=s["healthy"])}

    def summarize(s):
        return {"summary": f"{s['event']} {s['book']} {s['status']}"}

    def route(s):
        return {"PENDING": "review", "READY": "recover"}.get(s["status"], "summarize")

    graph = StateGraph(State)
    steps = [
        ("evidence_check", evidence),
        ("memory", memory),
        ("diagnose", diagnose),
        ("policy", policy),
        ("review", review),
        ("recover", recover),
        ("summarize", summarize),
    ]
    for name, node in steps:
        graph.add_node(name, node)
    graph.add_edge(START, "evidence_check")
    graph.add_edge("evidence_check", "memory")
    graph.add_edge("memory", "diagnose")
    graph.add_edge("diagnose", "policy")
    graph.add_conditional_edges("policy", route, ["review", "recover", "summarize"])
    graph.add_conditional_edges("review", route, ["recover", "summarize"])
    graph.add_edge("recover", "summarize")
    graph.add_edge("summarize", END)
    return graph.compile(checkpointer=InMemorySaver())


def config(event):
    return {"configurable": {"thread_id": event}}


def decision(event, allow):
    return Command(resume={"actor": "demo-operator", "event": event, "allow": allow})
