# Architecture

```
            visitor (browser, HttpOnly sandbox cookie)
                 │  static page: Overview · Playground · Approvals · Policies · Simulator
                 │               Transactions · Disputes · Evaluation · Audit
                 ▼
  web.py  (stdlib ThreadingHTTPServer, one process)
   ├─ visitor sandbox: policies (versioned), freeze, day ledger, sessions, audit log
   ├─ run    ─► agent.run(task, mandate, approver, task_budget, frozen)
   │             │  model turn (Groq live / recorded replay / scripted)
   │             ▼
   │           Gate.check(call)  ◄── policy.py: MandatePolicy (act / ask / block)
   │             │  ASK ─► approver ─► Approval inbox (one ask_id, one amount, expiry)
   │             ▼
   │           store.call(...)   ◄── store.py / merchant.py invariants (never pay more than owed)
   │             ▼
   │           Gate.executed()   ── audit entry gets executed=true only now
   │             ▼
   │           trace JSONL (every call: amount, decision, rule, reason, time)
   ├─ transactions / audit / reports  ◄── built from the traces (one source of truth)
   ├─ simulator  ─► replay.py: same Gate over recorded proposals, no model calls
   └─ evaluation ─► bench.py: strict scorer over the recorded benchmark run
```

## Components
| Module | Responsibility |
|---|---|
| `contracts.py` | Shared types: `Mandate`, `ToolCall`, `Decision`, `Policy`, `Store`, `BenchTask`. Unchanged by this work |
| `policy.py` | `MandatePolicy.decide` (rules in fixed order: freeze, category, daily, hard cap, task budget, auto limit), `Gate` (denial memory, execution flag), `AuditLog`, `parse_budget` |
| `agent.py` | The agent loop shared by both agents. Every tool call goes through `Gate` before the store |
| `store.py`, `merchant.py` | Mock shop and merchant back office with MCP-shaped tools and their own invariants |
| `recorded.py` | Replays a recorded run's model turns, or a script, through the real loop |
| `disputes.py` | Guided agent-to-agent claims: scripted turns, both sides gated |
| `replay.py` | Counterfactual replay and the policy simulator |
| `bench.py`, `tasks.py` | Benchmark tasks, expected ledgers, the strict scorer |
| `web.py` + `static/index.html` | The sandbox app. No build step, no front-end dependencies |
| `mcp_server.py` | The gated shop as an MCP server (the gate lives inside the server) |

## Invariants (each has a test)
- No money moves without `Gate.check`. A human approval can't override a BLOCK.
- **Task budget:** it can only tighten a mandate, never loosen it.
- **After a human denial:** further money moves in that task are blocked (`denied_earlier`).
- **Approvals:** an approval is bound to one `ask_id` and the amount shown. It expires closed, and answering
  twice fails.
- **Execution flag:** an audit entry is marked executed only after the store confirms.
- **Store limit:** the store never refunds, credits or replaces more than was paid on an order.
- **Daily limit:** it is re-checked under a lock at the moment money moves, so concurrent runs can't both
  slip under it.
- **Double submit:** a repeated `/api/run` with the same `request_id` returns the same run.
- **Visitor isolation:** one visitor's sessions, transactions and reports return 404 to everyone else.
- **Money:** integer rupees everywhere. Floats, NaN and bools are rejected.

## Data and retention
State is in memory, keyed by a random visitor id in an HttpOnly, SameSite=Lax cookie (Secure behind
HTTPS). Traces are written under `traces/web/<session>/`.
- **Retention:** a visitor's data is removed 24 hours after their last request, when there are more than
  2,000 visitors, or on restart. The Render free plan also wipes it on redeploy.
- **No personal data:** none is asked for. Analytics are counts by event name and experiment variant only.
- **Exports:** CSV/JSON exports and per-transaction reports contain only that visitor's sandbox data.

## Deployment
- **Live:** Render free plan, one Docker container (`Dockerfile`, `render.yaml`), deployed from `main`.
- **Health checks and cold starts:** `/healthz` answers before the host check, for the platform's probes.
  The page polls it while the free instance wakes, which takes about 10–60 s.
- **Alternative:** `vercel.json` can serve the static page from Vercel and proxy `/api` to Render. It is
  unused: one origin is simpler, and the cold start is the backend's anyway.
- **Rollback:** redeploy the previous commit in Render, or `git revert` on `main`.

## Why this shape
See [TRADEOFFS.md](TRADEOFFS.md). In short:
- **One process with stdlib only:** nothing to break on a free host.
- **The gate as a library:** every surface (CLI, web, MCP, replay) runs the same code.
- **Traces as the source of truth:** the ledger, audit, reports and simulator can't disagree.
