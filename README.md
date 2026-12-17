# HealOps • Who can retry a failed job?

A failed health check, an Airflow task error and a data drift alert need different responses. This standalone Python simulator tests whether an incident policy can distinguish them, resist duplicate events and preserve the reason for each decision.

**Reviewer path** — [Read the rules](engine.py) · [Review the race test](test_engine.py) · [Walk through the architecture](ARCHITECTURE.md)

## Run in under a minute

From this directory use Python 3.10+ with SQLite. No accounts, packages, GPU or Docker daemon are needed.

```bash
python3 demo.py
python3 -m unittest discover -v
```

Expected output from the demo

```text
E1 search-api READY -> SIMULATED -> RESOLVED
E2 daily-load PENDING -> READY -> SIMULATED -> RESOLVED
E3 risk-score REVIEW
E4 billing BLOCKED
E5 catalog READY -> SIMULATED -> ESCALATED
Simulated effects: 3
```

Five synthetic alerts are each delivered twice. An operator approves E2. The final health check fails for E5, so another delivery cannot quietly mark it healthy.

## Decision table

| Signal | Allowed action | Who decides? |
| --- | --- | --- |
| Unhealthy demo container | Simulate restart | Explicit rule, five-minute window |
| Failed pipeline task | Simulate one retry | Demo operator approves before expiry |
| Data shift | Investigate | Human review only |
| Unrecognized signal | None | Default deny |

```mermaid
flowchart TD
  A[Alert and evidence] --> B[Deduplicate by event ID]
  B --> C{Policy}
  C -->|Unhealthy container| D[Ready]
  C -->|Job failure| E[Pending approval]
  C -->|Drift or unknown| F[Review or block]
  E -->|Approved in time| D
  E -->|Denied or late| G[Stop]
  D -->|Before expiry| H[Record simulated effect]
  H --> I{Health check}
  I -->|Pass| J[Resolved]
  I -->|Fail| K[Escalated]
```

## Where the demo stops

This is an independent portfolio implementation using invented events. It does not restart services, call Airflow, invoke an LLM, read customer data or authenticate real people. The reviewer is a test value. All actions are database records. The architecture note separates implemented behavior from a proposed production integration.

**Try a change** — In `demo.py` change the approval at second 10 to a denial. Predict which two actions remain. Run the tests, add an assertion for the new trace and explain why a later retry must not override that decision.
