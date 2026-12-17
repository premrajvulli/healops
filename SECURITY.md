[HealOps](README.md)

# Security boundaries for incident automation

**What is trusted here?** The demo operator is local and the inputs are invented. The demo reviewer string is a fixture, not an authentication system. A real endpoint needs independent authentication and authorization.

| Risk | Current control | What a connected deployment still needs |
| --- | --- | --- |
| Instructions embedded in logs | Free text is never used to select an action or sent to the optional model | Redact sensitive fields before persistence and treat retrieved text as untrusted |
| Model recommends an unsafe action | Advice cannot set the policy state or invoke a tool | Narrow tool permissions, separate service identities and audit every invocation |
| Old approval applied to new incident | Event binding, explicit decision, expiry and duplicate checks | Bind the reviewer to role, tenant, plan digest, revision and resource version |
| Replay after a lost response | Unique local effect and state transition in one transaction | Provider idempotency key, reconciliation and stop on ambiguous completion |
| Model unavailable or malformed | Bounded response read, timeout and deterministic fallback | Service-level objectives, capacity limits and endpoint access controls |
| False recovery | Independent simulated health flag can escalate | Probe from the customer path and watch for reopening over time |

## Before connecting a tool

No privileged credentials should be available to diagnosis. Accept typed, allowlisted operations only. Reject stale plans when the deployment revision changes. Enforce per-service and global limits, require a named on-call owner and give operators a way to stop dispatch. Do not run this lab against live customer resources.

See [OWASP on excessive agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/) and [prompt injection](https://genai.owasp.org/llm2026/llm012026-prompt-injection/).
