# HealOps

**When is it safe to retry a failed job?** A crashed container can be restarted in this demo. A failed data load may already have written rows, so a person must approve its retry. A change in the data distribution needs investigation.

HealOps is an incident-response lab with a LangGraph workflow, a human approval step, a SQLite audit trail and an optional local model for diagnostic advice. Every alert is synthetic and every recovery is simulated.

[How it works](WALKTHROUGH.md) · [Policy and data model](ARCHITECTURE.md) · [Agent evaluation](EVALUATION.md) · [AI security](SECURITY.md) · [Kubernetes Job](deploy/README.md)

```mermaid
flowchart TD
  A[Alert] --> B[Validate target and find runbook]
  B --> C[Diagnostic advice]
  C --> D{Policy reads the signal}
  D -->|Unhealthy demo container| E[Simulate recovery]
  D -->|Failed data load| F{Human decision}
  F -->|Approved in time| E
  F -->|Denied or expired| G[Record outcome]
  D -->|Drift or unknown| G
  E --> H[Verify health]
  H --> G
```

## Start with the offline demo

From this directory, run `python3 demo.py`. It uses the Python standard library. A duplicate alert cannot cause a second simulated action.

```text
E1 search-api READY -> SIMULATED -> RESOLVED
E2 daily-load PENDING -> READY -> SIMULATED -> RESOLVED
E3 risk-score REVIEW
E4 billing BLOCKED
E5 catalog READY -> SIMULATED -> ESCALATED
Simulated effects: 3
```

## Make the decision yourself

Use a separate Python 3.12 environment. Run once with Enter to deny, then again with APPROVE. Each invocation creates a fresh exercise.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python operator_demo.py
python evaluate.py
python -m unittest discover -v
```

The workflow stops at `interrupt()`. Check the target, requested action and runbook. Only typing `APPROVE` within the five-minute window records a simulated retry. The graph uses an in-memory checkpoint and the demonstration assumes a trusted local operator. A process restart loses the session.

## What to inspect

| Question | Evidence |
| --- | --- |
| Can the model authorize a retry? | [Graph routing](agents.py) uses a validated signal. The model supplies display text only. |
| What stops two workers acting twice? | [SQLite transactions](engine.py) and [the concurrent-worker test](test_engine.py) |
| What happens if a reviewer approves too late? | [Graph tests](test_agents.py) advance an injected clock to the exact expiry boundary. |
| What if a model suggests a forbidden action? | [Nine fixtures](evaluate.py) run with deliberately bad advice. |

**Optional local inference.** If a compatible endpoint is already running on loopback port 8000 with a model named `Qwen/Qwen3-8B`, try `python operator_demo.py --model`. Only the signal category and fixed runbook hint are sent. Without this flag, the exercise uses the runbook alone. The optional GPU integration is separate from the verified offline tests.

This is a standalone reconstruction for learning and review. It contains no internal system access, production connectors or customer data.
