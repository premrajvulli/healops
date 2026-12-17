[Run HealOps](README.md)

# Incident review and recovery

## Implemented design

`IncidentStore` owns three SQLite tables. `incidents` stores one row per immutable alert ID with target, evidence, rule, state and deadline. `audit` stores ordered transitions. `effects` has a unique incident key. A transaction uses `BEGIN IMMEDIATE` to serialize competing writers before reading the current state.

| Method | Invariant | Failure behavior |
| --- | --- | --- |
| `detect` | A redelivery cannot extend an existing deadline | Reject changed evidence under the same ID |
| `decide` | Only a pending incident can become approved or denied | Reject wrong reviewer, expire at or beyond 300 seconds |
| `execute` | Only an unexpired READY incident records an effect | Replays return stored state. Failed health checks escalate. |
| `history` | Transitions have a stable database order | Empty list for unseen ID |

The clock and post-action result are inputs to make boundaries reproducible. Expiry is evaluated when deciding or executing. There is no background timer. A pending incident may stay visible until the next decision.

## What the concurrency test proves

Eight calls from four threads use independent SQLite connections to the same file. On reopening, one effect and three transitions remain. This demonstrates a **local database guarantee**. It cannot guarantee a remote restart happens exactly once. SQLite also serializes otherwise independent writes, limiting throughput.

## Proposed integration beyond this demo

```mermaid
flowchart TD
  M[Metrics and logs] --> E[Evidence collector]
  E --> P[Policy engine]
  E --> R[Similar incident retrieval]
  R --> L[LLM diagnosis]
  L -->|Advisory summary| H[Operator review]
  P -->|Approval needed| H
  H -->|Signed decision| V[Recheck policy and target]
  P -->|Allowed action| V
  V --> O[Transactional outbox]
  O --> W[Restricted worker]
  W --> C[Independent health check]
```

- Collect redacted evidence. A proposed pgvector index would retrieve similar incidents within one tenant. A model could summarize causes with evidence references. It would receive no execution credentials.
- Bind approval to the incident, resource version, planned action, policy version, reviewer and expiry. Recheck current health before executing. Reject stale plans or changed resources.
- Commit an action intent and an outbox record together. Pass a stable operation ID to a worker. If the remote service cannot deduplicate and the response is lost, inspect actual state before retrying. Escalate ambiguous results.
- For an Airflow retry, check partial writes and the logical run ID. Require idempotent sinks or reconciliation. Approval alone cannot prevent duplicate writes.
- Track age of pending approvals, attempted duplicate actions, recovery time, verification failures and incidents reopened after apparent recovery. Define a global kill switch and rate limits before connecting any live worker.

## Design decision

A deterministic table makes the policy reviewable and easy to test. A model can help explain noisy evidence, but its variability makes it a poor authority for execution. Introduce retrieval only after measuring whether it improves diagnosis on a labeled set of synthetic incidents.
