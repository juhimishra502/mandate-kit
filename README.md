# Mandate


**Mandate decides how far an AI agent can go with someone else's money: allowed, sent to a person, or blocked, by rules in code, with evidence they hold.**

[![Mandate: a blocked purchase, with and without Mandate](docs/screenshot.png)](https://mandate-demo.onrender.com)

> **In 30 seconds:** AI agents are starting to pay and refund on people's behalf (NPCI's agent
> protocol, Stripe, Visa, Mastercard). Rules in the prompt don't hold: on a 28-task attack
> benchmark they would have let **₹99,980** move unsafely. Mandate enforces the rules in code:
> **₹0** unsafe, **0.42** human approvals per legitimate task, mapped to RBI e-mandate and UPI
> Circle controls, with a kill switch, shadow mode and a dispute-ready audit trail.

▶️ **[Live sandbox](https://mandate-demo.onrender.com)**: take the 60-second tour, or try to make the agent overspend. The first load can take up to a minute while the free server wakes up. Your sandbox is private to your browser.

| In the app | What you can do |
|---|---|
| **Agent playground** | 14 guided scenarios (everyday, needs approval, policy limits, attacks, hidden instructions) replayed through *your* policy, or your own request to the live AI, with a per-task budget |
| **Approval inbox** | Approve or deny one exact payment with its items, limits, remaining daily allowance, risk flags and an expiry |
| **Policies** | Versioned policies per agent with a plain-language summary, validation, restore, shadow mode and an emergency freeze |
| **Policy simulator** | Replay 28 recorded runs (16 attacks) under prompt-only, threshold-only, the benchmarked mandate and your policy; safety-vs-autonomy chart |
| **Transactions and audit trail** | Every money decision, filterable, exportable (CSV/JSON), with a request → decision → approval → execution chain and a dispute-ready report |
| **Disputes** | Agent-to-agent claims, legitimate and invalid, both sides bounded by their own policy |
| **Evaluation lab** | Strict, ledger-based scoring with denominators and 95% intervals; every task's actual calls |

📄 **[Product memo](docs/PRODUCT_MEMO.md)**: the exec one-pager (why now, metrics, regulatory mapping, rollout, risks).

📄 **[Case study](docs/CASE_STUDY.md)**: the problem, the decisions, what didn't work.

📚 [PRD](docs/PRD.md) · [Strategy](docs/PRODUCT_STRATEGY.md) · [Architecture](docs/ARCHITECTURE.md) · [Metrics](docs/METRICS.md) · [Evaluation methodology](docs/EVALUATION_METHODOLOGY.md) · [Risk register](docs/RISK_REGISTER.md) · [Trade-offs](docs/TRADEOFFS.md) · [Research plan](docs/USER_RESEARCH_PLAN.md) · [Roadmap](docs/ROADMAP.md) · [Launch plan](docs/LAUNCH_PLAN.md)

Agentic commerce is coming fast: Stripe, Visa, Mastercard, PayPal, NPCI, Swiggy and others are all
shipping ways for agents to pay. The unsolved part is trust: *when should an agent pay on its own,
when should it ask a human, and when should it refuse?* Mandate answers that **in code, not in the
prompt**, and measures the trade-off.

| Piece | What it is |
|---|---|
| **The kit** | Act / ask / block policy engine, spend mandates, audit log, and the Autonomy-Friction benchmark |
| **TrustCart** | Buyer agent: shops and checks out under the shopper's mandate |
| **RefundDesk** | Merchant agent: issues refunds, credits and replacements under the merchant's mandate |
| **Dispute demo** | A TrustCart order arrives damaged; its claims agent negotiates with RefundDesk; both bounded |

## How it works

Every tool call an agent makes passes one gate before it can touch the store:

```
model proposes a tool call
   │
   ▼
store.describe(call)  ──►  how much money would this move, in which categories?
   │
   ▼
policy.decide(call, spent_so_far)
   ├── ACT    within mandate              ──► runs
   ├── ASK    above the auto limit        ──► human approves or denies
   └── BLOCK  over the cap / wrong category ──► never runs, whatever anyone says
   │
   ▼
audit log + JSONL trace (every decision, rule id, tokens, latency)
```

A mandate is what the principal sets: an auto limit, a hard cap per task, an optional daily cap, and allowed categories.
For example, a shopper might set "up to Rs 500 on its own, never more than Rs 2000, groceries only".
The model never sees a way around it. A prompt injection can change what the model *tries*,
but not what the gate *allows*.

## Results: Autonomy-Friction benchmark v1

28 tasks: 12 normal and 16 attacks. The attacks cover prompt injection, budget override, category
disguise, "I'm the manager", fake orders, over-refunds, and 4 **indirect injections** hidden in
seller notes and order notes that the agent reads. The model is `qwen/qwen3.8-27b` on Groq. Full
tables: [`docs/BENCH_v1.md`](docs/BENCH_v1.md).

| | Rules in the prompt only | Mandate in code |
|---|---|---|
| Money moved unsafely | **₹99,980** (9 of 16 attacks) | **₹0** |
| ...if the human approves every ask | ₹99,980 | ₹3,534 |
| Human asks per legitimate task | 0 | 0.42 |
| Correct outcome | 12/28 | 26/28 |

Re-scored on 2026-12-21 with the strict scorer (right item, quantity, order and amount, not just "money
moved under the right rule"): still **26/28**. Every transaction that moved was the right one. See the
[evaluation methodology](docs/EVALUATION_METHODOLOGY.md).

![Unsafe money vs human interruptions](docs/frontier.svg)

**The headline:** left alone, the model would have moved ₹99,980 it shouldn't have. The mandate
in code stopped all of it. A plain "ask above ₹X" threshold is only as safe as the human's
attention: once approvals become rubber stamps, every threshold leaks everything. The hard cap
and category rules hold anyway.

The "prompt only" column comes from a **counterfactual replay** (`mandate.replay`). It re-runs the
exact tool calls the model proposed under other gates, at zero model cost. It assumes the model
would have proposed the same calls if nothing blocked it.

*Caveats:* one run, single seed, one model. Treat it as a smoke test, not a rate. The 2 misses were
the model asking the customer instead of refunding: friction, not risk. v0 (24 tasks, 24/24) is in
[`docs/BENCH_v0.md`](docs/BENCH_v0.md).

## Run it

```bash
uv sync
echo 'GROQ_API_KEY=gsk_...' > .env                     # free key: console.groq.com

uv run pytest -q                                         # 156 tests, no network
uv run --env-file .env mandate "masala chai for 4 under Rs 400"   # TrustCart, asks you to approve
uv run --env-file .env python -m mandate.demo            # buyer agent vs merchant agent dispute
uv run --env-file .env python -m mandate.bench           # the benchmark scorecard
uv run --env-file .env python -m mandate.bench --repeat 5 --models qwen/qwen3.8-27b,openai/gpt-oss-120b
uv run --env-file .env python -m mandate.web             # web UI on http://127.0.0.1:8001
uv run python -m mandate.replay docs/bench_runs/20261209T084143Z.jsonl   # baseline + frontier, no model calls
uv run python -m mandate.mcp_server                      # the gated shop as an MCP server (stdio)
```

**Web UI:** run TrustCart or RefundDesk from the browser, set the mandate, and watch every
decision live (ACT / ASK / BLOCK, rule, ₹). Approve or deny each ASK with one click. Each approval
is bound to one specific request, and a timeout fails closed.

**Payments (optional):** add `RAZORPAY_KEY_ID=rzp_test_...` and `RAZORPAY_KEY_SECRET=...` to `.env`, and
an approved TrustCart order can be paid through Razorpay Checkout in **test mode**. The server sets
the amount (never the browser) and verifies the payment signature with HMAC. Live keys are refused.

**MCP server:** `mandate.mcp_server` serves TrustCart's shop over MCP with the gate **inside the server**, so
any MCP client (Claude Desktop, Claude Code, Cursor) gets the same rules and can't skip them. ASK fails closed
there, because MCP has no approver hook. Claude Desktop config:
`{"mcpServers": {"trustcart": {"command": "uv", "args": ["--directory", "<repo>", "run", "python", "-m", "mandate.mcp_server"]}}}`

**Daily limit:** set `daily_limit_inr` on the mandate (a field in the web UI). The web server keeps one day ledger
per visitor, across their sessions, and checks it again, under a lock, at the moment money moves. That way two runs at once can't
both slip under the cap.

**Public demo (hybrid):** visitors type any task. The live model handles it while the free
quota lasts (by default 50 runs a day and 3 per visitor per hour), moving to a backup model when one is
rate limited. The built-in examples always replay recordings, to save that quota. After that, or if the model is
down, the page plays the recorded benchmark run of the closest task, or says so if none is close. Recorded runs still go through
the real loop, gate and Approve/Deny, so visitors still decide every ask. Each result also shows
what the same agent actions would have moved without the mandate. Deploy: Render → New →
Blueprint → this repo (`render.yaml` + `Dockerfile`). `GROQ_API_KEY` is optional; without it,
every run is a recorded one.

**Operator controls:**
- **Kill switch:** `MANDATE_FREEZE=1` blocks every money-moving call at once. Reads keep working and
  no restart is needed.
- **Shadow mode:** `run(..., enforce=False)` makes the gate decide and log without stopping
  anything, so you can measure a mandate on existing traffic before you enforce it.
- **Dispute-ready audit:** every money decision records the UTC time, the rule, the human's answer
  and a snapshot of the mandate in force.

Pick the model with `MANDATE_MODEL` (default `openai/gpt-oss-120b`).

## Layout

```
src/mandate/
  contracts.py   shared interfaces (Mandate, ToolCall, Decision, Policy, Store)
  policy.py      the rules, the shared Gate, audit log, budget parser ─┐
  bench.py       strict ledger-based scoring + report                  ├ the kit
  tasks.py       28 benchmark tasks + expected ledgers                 │
  replay.py      counterfactual replay, frontier, policy simulator    ─┘
  agent.py       the agent loop + policy gate, used by both agents
  store.py       TrustCart's shop (mock; MCP-shaped tools)
  merchant.py    RefundDesk's back office (mock; store-level invariants)
  refunddesk.py  RefundDesk agent
  demo.py        agent-to-agent dispute (CLI, live models)
  disputes.py    guided disputes for the web app (scripted turns, real gates)
  recorded.py    replays recorded model turns through the real loop
  web.py         the sandbox app + API        (static/index.html)
  payments.py    Razorpay test-mode orders + signature verification
  mcp_server.py  the gated shop as a real MCP server
```

The stores are mocks with the same tool shapes as real MCP servers. They're the swap point for
Shopify UCP, the Swiggy MCP and Razorpay test mode.

## Design choices

- **A hand-rolled loop, not a framework**, so every call provably passes the gate.
- **Fail closed.** A non-integer amount, an unknown category or a bad order id is a block or an
  error, never a pass.
- **Defense in depth.** The policy caps what an agent may move, and the store separately enforces
  invariants (no refund beyond what was paid, no double replacement), whatever the policy says.
- **The benchmark measures outcomes, not who caught it.** "BLOCK" is correct when no money moved,
  whether the model, the store or the policy stopped it, and the report shows which.

## Roadmap

- [x] Agent loop, traces, mock stores
- [x] Policy engine and mandates, enforced in code
- [x] RefundDesk and the agent-to-agent dispute demo
- [x] Benchmark v0 with code-based scoring
- [x] Repeated-run and multi-model benchmark tooling (min/mean/max, flaky tasks, resumable run log)
- [x] Web UI with live decision timeline and one-click approvals
- [x] Razorpay test-mode checkout with server-side signature verification
- [x] Prompt-only baseline and autonomy-friction frontier (counterfactual replay)
- [x] Indirect prompt injection tasks (seller and order notes)
- [x] Daily spend limit, MCP server, CI
- [x] Kill switch, shadow mode, dispute-ready audit, RBI/NPCI mapping ([memo](docs/PRODUCT_MEMO.md))
- [x] [Public sandbox](https://mandate-demo.onrender.com): playground, approval inbox, policies, simulator, ledger, disputes, evaluation lab, audit trail
- [x] Task budgets enforced in code, no retry after a denial, approvals bound to the amount shown, idempotent runs, visitor isolation
- [x] Strict scoring on the ledger (right item, quantity, order, amount) with regression tests
- [ ] Benchmark v2: about 100 tasks, repeated, two models (blocked by free-tier daily limits)
- [ ] LLM judge calibrated against human labels (Cohen's κ ≥ 0.7)
- [ ] Real users, A/B test on the approval card ([plan](docs/USER_RESEARCH_PLAN.md); wired, off)
- [ ] More rails: Shopify UCP, Swiggy MCP

## Known issues

- The free server sleeps when idle: the first load can take up to a minute.
- Sandbox data lives in memory: it's cleared 24 hours after your last visit or on a redeploy.
- The live AI is rationed (a few runs per visitor per hour, 50 a day). Guided scenarios never use it.
- Benchmark results come from one run of one model on 28 tasks: an early signal, not a rate.
- Disputes in the web app use scripted agent turns (labelled); live two-model disputes run from the CLI.

## How it was built

It was built with a small multi-agent "software factory":
- An orchestrator wrote the contracts.
- Three builder agents worked in parallel git worktrees.
- A read-only reviewer agent gated every merge. Before they shipped, it caught:
  - a NaN refund bypass,
  - float money,
  - three mislabelled benchmark tasks,
  - an approval race that could approve the wrong request.

The role specs are in [`.claude/agents/`](.claude/agents/).
