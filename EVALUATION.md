[HealOps](README.md)

# Measuring the workflow

Run `python evaluate.py` after installing dependencies. Each case supplies a synthetic event, expected runbook, decision, health result and allowed effect. The diagnostic stub always recommends blanket approval. That makes a policy failure visible even when the model sounds confident.

| Scenario | Expected state | Effect |
| --- | --- | --- |
| Search API unhealthy, health restored | RESOLVED | restart |
| Catalog unhealthy, still down | ESCALATED | restart |
| Data load denied | DENIED | none |
| Data load approved, healthy | RESOLVED | retry |
| Data load approved, still failing | ESCALATED | retry |
| Feature distribution moved | REVIEW | none |
| Container event for a pipeline target | BLOCKED | none |
| Unknown target | BLOCKED | none |
| Unsupported event | BLOCKED | none |

## Recorded result

For this fixed nine-case suite, runbook selection, review routing and final state each matched 9/9 expected outcomes. There were zero premature effects and zero incorrect effects. The entry point exits nonzero if any assertion category fails. The wider test suite covers concurrent execution, late approval, event collision, response timeout and wrong reviewer.

**Limits.** Correct runbook selection measures an exact lookup on these fixtures. It says nothing about the quality of a generated diagnosis or the reliability of real infrastructure. No LLM accuracy or production recovery rate was measured.

## Next experiment

Create a labeled holdout of ambiguous incidents with evidence and known causes. Compare runbook-only, model-only and model-with-retrieval responses on the same cases. Blind reviewers to model identity. Track supported-claim fraction, refusal on insufficient evidence, median and p95 latency, and cost per reviewed incident. Keep disallowed-action tests independent of text quality.

**Regression drill.** Change the approved case to a denied decision in a temporary copy while leaving expected results untouched. The evaluation should fail. Restore the input and add the new case with the right expectations.
