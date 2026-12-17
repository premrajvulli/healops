"""Review one synthetic event in the terminal. Approvals never leave this process."""

import argparse
import time

from agents import config, decision, local_model, workflow
from engine import IncidentStore


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--model", action="store_true", help="Ask a local Qwen endpoint for advice"
    )
    args = parser.parse_args()
    event = "A-17"
    store = IncidentStore()
    try:
        start = time.monotonic()
        graph = workflow(
            store,
            local_model if args.model else None,
            lambda: int(time.monotonic() - start),
        )
        context = config(event)
        state = graph.invoke(
            {
                "event": event,
                "target": "daily-load",
                "kind": "airflow_failed",
                "evidence": "upstream timeout before simulated writes",
                "healthy": True,
            },
            context,
        )
        print("Request:", state["__interrupt__"][0].value)
        print("Advisory text:", ascii(state["diagnosis"]))
        answer = input("Type APPROVE to allow this simulated retry, or Enter to deny: ")
        state = graph.invoke(decision(event, answer == "APPROVE"), context)
        print(state["summary"])
        print("Audit:", store.history(event))
        print("Simulated actions:", store.effects())
    finally:
        store.close()


if __name__ == "__main__":
    main()
