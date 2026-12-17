[HealOps](README.md)

# Follow one failed data load

A scheduled load times out after contacting an upstream service. A second attempt could duplicate rows. Before approving it, check the run ID, target partition, partial writes and whether the sink can safely upsert. In the synthetic A-17 example the upstream failed before the simulated write.

## How the graph is divided

| Responsibility | Implementation | Boundary |
| --- | --- | --- |
| Monitor and evidence | Synthetic event in [operator_demo.py](operator_demo.py) and inventory check | Incoming log text cannot choose the operation. |
| Correlation and memory | Map a known target and signal to one of three runbooks | Deterministic lookup. No semantic retrieval required in the local version. |
| Diagnosis | A fixed runbook or optional local model | Output is advisory plain text. Model failures fall back to the runbook. |
| Policy | [IncidentStore.detect](engine.py) | Maps the validated event to READY, PENDING, REVIEW or BLOCKED. |
| Human review | [LangGraph interrupt and resume](agents.py) | The interrupt happens before any decision write. Resume uses the same thread ID. |
| Recovery and verification | One transaction records an effect and the supplied health outcome | A failed post-check escalates instead of retrying forever. |
| Summary | Return event ID, runbook ID and final state. Query the ordered audit. | The summary reflects stored transitions. |

The graph uses deterministic nodes for operations that require a reproducible answer. Only diagnosis can call a language model. Adding a model to the policy step would make an approval boundary harder to test.

## The approval path

```mermaid
sequenceDiagram
  participant G as Graph
  participant D as Incident store
  participant H as Operator
  G->>D: Record A-17 as pending
  G-->>H: Interrupt with target and expiry
  H->>G: Resume the same thread with a decision
  G->>D: Check reviewer, event and deadline
  alt Approved and current
    D-->>G: Ready
    G->>D: Simulate retry and verify result
  else Denied or late
    D-->>G: Stop without an effect
  end
```

A resumed graph can re-enter the review node. Code before the interrupt must be safe to repeat. The decision write happens after the interrupt. On timeout the store records EXPIRED when the action is attempted. Expiry is not a background task.

## Mapping the small demo to a fuller system

A larger design can use Prometheus alerts for detection, Loki for a bounded log sample, Airflow for task state, Evidently for drift reports, and a FastAPI review endpoint backed by a durable checkpoint store. PostgreSQL and pgvector could retrieve similar resolved incidents after tenant and service filtering. Store evidence references and incident outcomes, then evaluate whether retrieved examples improve diagnosis before making them a dependency.

For retrieval, compare labeled relevant cases against the first five results. For diagnosis, have a reviewer mark every claim supported, contradicted or missing evidence. For execution, keep a separate policy test suite with zero unauthorized effects as the release condition. Production connectors and distributed recovery are design extensions.

[LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) · [vLLM serving](https://docs.vllm.ai/en/latest/serving/openai_compatible_server/)
