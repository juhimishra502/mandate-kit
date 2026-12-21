# Launch plan (for a team adopting Mandate on a real flow)

Start with one low-risk flow, for example grocery re-orders with a ₹500 auto limit and a ₹2,000 cap. Each
stage needs explicit exit criteria before the next one starts.

| Stage | What happens | Exit criteria | Rollback |
|---|---|---|---|
| 0. Offline replay | `mandate.replay` re-runs historical agent proposals under the candidate policy | Unsafe ₹ = 0 on known-bad cases; false escalation < 5% on legitimate traffic | n/a |
| 1. Shadow | `enforce=False`: the gate decides and logs, but doesn't stop anything | Gate and human agreement ≥ 99% on legitimate traffic for 2 weeks; every disagreement reviewed | Turn off logging |
| 2. Canary at 1% | Enforced for 1% of users, with low limits and the kill switch armed | 0 unauthorised-loss incidents; ask rate within budget; p95 approval time within SLA | Kill switch (`MANDATE_FREEZE=1`), then revert the policy version |
| 3. Ramp to 10%, then 50% | Same checks, weekly review | As above, plus approval rate stable (no fatigue signal) | Policy restore to the previous version |
| 4. General availability | User-set limits; defaults reviewed quarterly | Guardrails tracked weekly; the kill switch stays | Same |

## Dependencies
- Payment provider test, then live credentials (test mode only in this project).
- Risk sign-off on the default limits and categories.
- Support playbook for disputes, using the transaction report.
- Legal review of liability for agent-initiated payments.

## Failure scenarios and responses
- **A spike in blocks:** check for a policy regression or a model change. Compare with replay before
  touching limits.
- **The approval rate climbs toward 100%:** a fatigue signal. Lower the ask volume (raise the auto limit
  where replay shows it's safe) rather than removing approvals.
- **The provider goes down:** agents can't propose. Nothing moves, so this is safe by default. Communicate
  the degraded mode.
- **An unexpected loss:** freeze, export the audit, reproduce it in replay, then add a test and a rule
  before unfreezing.

## The public sandbox (this repo)
- **Hosting:** live on Render's free plan, deployed from `main`. CI runs the tests and a Docker smoke test.
- **Verification after each deploy:** a scripted Chrome pass over every page at eight widths from 320 to
  1920 px, the guided tour, approvals, all nine disputes, exports, freeze and reset.
- **Rollback:** redeploy the previous commit in Render.
