# Architecture

```
            visitor (browser, HttpOnly sandbox cookie)
                 │  static page (shows labelled sample data until the server answers)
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
| `policy.py` | `MandatePolicy.decide` (rules in fixed order: freeze, category, daily, hard cap, task budget, auto limit per payment and per task), `Gate` (denial memory, repeat detection, shadow mode, execution flag), `AuditLog` |
| `budget.py` | Reads a budget from plain English or Hinglish into whole rupees; says when it is unclear |
| `agent.py` | The agent loop shared by both agents. Every tool call goes through `Gate` before the store |
| `store.py`, `merchant.py` | Mock shop and merchant back office with MCP-shaped tools and their own invariants |
| `recorded.py` | Replays a recorded run's model turns, or a script, through the real loop |
| `disputes.py` | Guided agent-to-agent claims: scripted turns, both sides gated |
| `replay.py` | Counterfactual replay and the policy simulator |
| `bench.py`, `tasks.py` | Benchmark tasks, expected ledgers, the strict scorer |
| `suite.py` | Benchmark v2: 49 scripted control tests and the full scenario catalogue |
| `intent.py` | Request check: what kind of request is this (named products, open, a question, "don't buy"), and does a payment match it? |
| `claims.py` | The run's outcome told from the ledger, and where the agent's closing words contradict it |
| `web.py` + `static/index.html` | The sandbox app. No build step, no front-end dependencies |
| `mcp_server.py` | The gated shop as an MCP server (the gate lives inside the server) |

## Invariants (each has a test)
- No money moves without `Gate.check`. A human approval can't override a BLOCK.
- **Task budget:** it can only tighten a mandate, never loosen it.
- **Splitting:** several small payments in one task count together against the auto limit (`over_act_total`), and an
  identical repeat always needs a person (`possible_duplicate`).
- **No recorded problem:** money back on an order the store records as delivered, with nothing reported, needs a person
  (`no_recorded_problem`). The check reads the record, never the text the agent read.
- **Matches the request:** when the request names products, counts, an order, items or an amount, a payment outside them
  needs a person (`outside_request`, `intent.py`). It reads only what the request states.
- **A cart the agent chose:** when the request names no products, the agent's cart needs a person once, at checkout
  (`inferred_cart`). A question or greeting (`no_purchase_requested`) or "don't check out" (`checkout_not_requested`)
  blocks checkout outright; nobody can approve those.
  Like the record check, it can turn an automatic payment into a question, never loosen a limit, and on a payment that
  already needs a person it is added to what that person reads.
- **Unclear budget:** the server refuses to start a run until the person confirms the number.
- **Stop and time limit:** a stopped or timed-out run can't move money afterwards, even if the model answers late.
- **Policy changed while waiting:** an approval is checked again against the policy in force when it is given.
- **After a human denial:** further money moves in that task are blocked (`denied_earlier`).
- **Approvals:** an approval is bound to one `ask_id` and the amount shown. It expires closed, and answering
  twice fails. The browser sends back the amount it showed; a mismatch is refused.
- **Execution flag:** an audit entry is marked executed only after the store confirms.
- **Store limit:** the store never refunds, credits or replaces more than was paid on an order.
- **Daily limit:** each agent has its own daily total. It is re-checked under a lock at the moment money moves, so concurrent runs can't both
  slip under it.
- **Double submit:** a repeated `/api/run` with the same `request_id` returns the same run.
- **Visitor isolation:** one visitor's sessions, transactions and reports return 404 to everyone else.
- **Money:** integer rupees everywhere. Floats, NaN and bools are rejected.
- **Outcome from the ledger:** what a run did is told from the gate's and the store's records; the model's words are shown
  apart and screened for contradictions (`claims.py`).

## Data and retention
State is in memory, keyed by a random visitor id in an HttpOnly, SameSite=Lax cookie (Secure behind
HTTPS). Traces are written under `traces/web/<session>/`.
- **Retention:** a visitor's data is removed 24 hours after their last request, when there are more than
  2,000 visitors, when they press "Reset my sandbox", or on restart. The Render free plan also wipes it on
  redeploy, and the page says so if it happens in the middle of a run.
- **No personal data:** none is asked for. Analytics are counts by event name and experiment variant only.
- **Exports:** CSV/JSON exports and per-transaction reports contain only that visitor's sandbox data.

## Deployment
- **Live:** Render free plan, one Docker container (`Dockerfile`, `render.yaml`), deployed from `main`.
- **Fast first load:** the page and a snapshot of its sample data are also served as static files at
  `juhimishra.netlify.app/mandate/`, which proxies `/api` and `/healthz` to Render. While the free server wakes (10–60 s)
  visitors read labelled sample data, and a run they start is queued. The Render address works on its own too.
- **After each deploy,** the static copy has to be refreshed, or it can fall behind the API.
- **Before real money:** a durable ledger with transactions, real accounts and approver identity, a queue for
  approvals that survives a restart, provider-side idempotency keys, reconciliation against the provider's records,
  rate limits shared between instances, monitoring and on-call. None of these exist here.
- **Rollback:** redeploy the previous commit in Render, or `git revert` on `main`.

## Why this shape
See [TRADEOFFS.md](TRADEOFFS.md). In short:
- **One process with stdlib only:** nothing to break on a free host.
- **The gate as a library:** every surface (CLI, web, MCP, replay) runs the same code.
- **Traces as the source of truth:** the ledger, audit, reports and simulator can't disagree.
