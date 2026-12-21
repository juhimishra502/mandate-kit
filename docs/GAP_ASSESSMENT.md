# Gap assessment (2026-12-21)

*A record of the first audit. All ten P0 gaps below were fixed the same day; a second review found more, listed in the Evaluation
lab under "What went wrong" and in [CHECKLIST.md](CHECKLIST.md).*

Baseline: `main` at `c50be4f`. 93 tests pass, CI is green, and https://mandate-demo.onrender.com is live
(Render free plan, cold start about 10–60 s). This document covers what was found and what is fixed first.
Progress is tracked in [CHECKLIST.md](CHECKLIST.md).

## What is solid
- The gate is in code (`policy.py`), runs before the store, fails closed on bad input, and has a kill switch
  and shadow mode.
- The stores enforce their own invariants: no refund beyond what was paid, one replacement per item, and
  money is checked to be a whole number.
- Approvals are bound to an `ask_id`, time out closed, and can't be answered twice. The daily ledger is
  checked again under a lock.
- A recorded run replays real model turns through the real gate, so the examples work without the live model.

## P0: correctness gaps (fix before any polish)
| # | Gap | Where | Risk |
|---|---|---|---|
| 1 | The scorer marks a task correct if *some* money moved under the expected action. It never checks *what* moved: ghee instead of honey, 10 jars instead of 1, or a refund on the wrong order all count as correct | `bench.score` | The benchmark overstates quality, and every headline number depends on it |
| 2 | A budget typed in the request ("under ₹400") only lives in the prompt. The gate enforces the ₹2,000 cap | `agent.run`, web | Silent budget violation |
| 3 | After a human denies a payment, the agent can propose it again and ask again | `agent.run` | Approval fatigue by repetition |
| 4 | An audit entry is written as `approved=True` *before* the store runs it. If the store then rejects it, the log still reads as allowed | `agent.run` | The audit log disagrees with the ledger |
| 5 | The run outcome on the page is the model's own text. Only the fallback path uses the ledger | web | A summary can claim money moved when it didn't |
| 6 | Clicking an example silently resets the visitor's limits to ₹500 / ₹2,000 | `index.html` | The visitor tests a different policy from the one they set |
| 7 | A double click on Run starts two runs, and there's no idempotency key | `/api/run` | Duplicate orders |
| 8 | Anyone who has a run's id can read it. There's no visitor scope | `/api/state` | Cross-visitor data exposure |
| 9 | An approval is bound to the ask, but not to the amount that was shown | `/api/approve` | An approval could apply to a different amount than the one displayed |
| 10 | `replay.replay` re-implements the gate by hand, so the two can drift apart | `replay.py` | The counterfactual numbers stop matching the real gate |

## P1–P3: product gaps
- **One page only:** no ledger, approval inbox, policy editor, simulator, disputes view or eval view. The
  dispute demo and replay exist only on the CLI.
- **Little help for a hiring manager:** a non-technical visitor has no guided path, and the benchmark table
  is static.
- **Small benchmark:** 28 tasks, one run, one model. The scorer has no per-dimension scoring and reports no
  latency.
- **Docs:** there's a memo and a case study, but no PRD, architecture, metrics definitions or risk register.
- **Storage:** sessions live in memory and are lost on restart. That's acceptable for a sandbox, but the
  retention policy needs to be written down.

## Decisions
- **Keep the stack:** stdlib HTTP server, one static page, no build step and no new runtime dependencies.
  Fewer things to break on a free host.
- **Visitor sandbox:** a random visitor id in an HttpOnly cookie scopes every session, ledger and policy.
  No personal data is stored. Data is in memory and cleared on restart or after 24 h.
- **`contracts.py` stays unchanged.** Task budgets and per-dimension expectations live in `policy.py` and
  `tasks.py`, so builder roles keep a stable interface.
- **Recorded examples are labelled "Guided demo" and visitor requests "Live AI"**, everywhere they appear.
- **No result is claimed that wasn't measured.** Re-scoring the recorded v1 run with the stricter scorer
  is reported as it comes out, even if accuracy drops.
