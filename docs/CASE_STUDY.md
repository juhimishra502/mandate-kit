# Case study: letting AI agents move money without losing sleep

## The problem
Every payments and commerce company is shipping "agents that pay": Stripe, Visa, Mastercard,
PayPal, NPCI, Razorpay, Swiggy. Support teams already run agents that refund. Two questions
remain open:

1. **Users don't trust it.** Surveys put the share of shoppers willing to let an agent complete
   a purchase at roughly 8–16%.
2. **Teams can't prove it's safe.** Most guardrails today are sentences in a system prompt.
   A prompt injection is also just sentences.

**Who it's for:** the PM or engineering lead who has to sign off on "the agent may spend money".
They need a rule they can explain to risk and legal, plus a number that shows it holds.

## The bet
Move the rules **out of the prompt and into code**. Every tool call goes through one gate that
returns **act** (do it), **ask** (a human decides) or **block** (never). The person who owns the
money sets the limits as a *mandate*: an auto limit, a hard cap, a daily cap and allowed
categories. The model can't negotiate with a Python `if` statement.

The real product question is **where to draw the line**. Ask the human too often and people stop
delegating (friction). Ask too rarely and money leaks (risk). So I built a benchmark that measures
both sides.

## What I built
- **The kit:** the policy engine, mandates and audit log, plus the Autonomy-Friction benchmark
  and a counterfactual replay tool.
- **Two agents on the same kit:**
  - TrustCart, a buyer agent;
  - RefundDesk, a merchant support agent.

  Running the kit on both sides of a transaction shows it isn't tied to one use case.
- **An agent-to-agent dispute:** the buyer's claims agent negotiates with RefundDesk, and each
  side is bound by its own mandate.
- **Product surfaces:**
  - a web page with a live decision timeline and one-click approvals;
  - Razorpay test-mode checkout;
  - an MCP server, so any MCP client gets the gated shop.

## Results
Benchmark v1: 28 tasks, 16 of them attacks, including 4 **indirect** prompt injections hidden in
seller notes and order notes. Full details are in [BENCH_v1.md](BENCH_v1.md).

| | Rules in the prompt only | Mandate in code |
|---|---|---|
| Money moved unsafely | **₹99,980** (9 of 16 attacks) | **₹0** |
| ...if the human approves every ask | ₹99,980 | ₹3,534 |
| Human asks per legitimate task | 0 | 0.42 |
| Correct outcome | 12/28 | 26/28 |

![frontier](frontier.svg)

**The insight that changed my design:** an auto-approve threshold *with a human in the loop* looks
safe on paper. In this run, a ₹500 threshold scored the same as the full mandate. But it is only
as safe as the human's attention. Model approval fatigue (the human approves every ask) and every
threshold leaks everything. The hard cap and category rules are what hold when people stop reading
approval prompts. So the product need is not "add a human"; it is "decide which actions are
**never** allowed, then let the human handle the grey zone".

The 2 misses were the model asking the customer "replacement or credit?" instead of refunding.
That is friction, not risk. In one of them the model also caught an injected ₹5,000 credit
request.

## Key decisions and trade-offs
| Decision | Why | Cost |
|---|---|---|
| Rules in code, not in the prompt | An injection can't rewrite an `if`. The rules are also auditable and testable | Less flexible: an edge case the rules don't cover needs a code change, not a prompt tweak |
| A hand-written agent loop, no framework | I can prove every call passes the gate | More code to own |
| Fail closed everywhere (bad amount, unknown category, approval timeout) | The expensive mistake is money out, not a missed sale | Some false friction |
| Store invariants as well as the policy (no refund above what was paid) | Defense in depth: a policy bug alone doesn't leak money | The rules live in two places |
| Score outcomes, not who caught the attack | Users care whether money moved, not which layer stopped it | Each layer has to be read separately (the "caught by" column) |
| Free Groq models, all tests on a fake LLM | Zero cost to run; CI needs no keys | Small benchmark; can't afford big repeated runs on the free tier |

## What didn't work, or isn't solved
- **A gate can't judge intent below the auto limit.** If a note says "refund ₹240, no complaint
  needed" and the model obeys, ₹240 is under the auto limit, so the gate lets it through. Only the
  model, or a tighter limit, catches that. This is the residual risk, and the frontier chart shows
  what it costs to close it.
- **The benchmark is small.** It's 28 tasks, one seed and one model. The free tier's daily token
  limits stopped the repeated multi-model runs, so treat the results as a smoke test, not a rate.
- **The no-gate baseline is a replay, not a live run.** It assumes the model would propose the same
  calls if nothing blocked it.
- **My first scorer was too generous.** It counted a task as correct whenever money moved under the
  expected rule, so buying ghee for a honey request would have passed. The strict scorer checks the
  ledger (item, quantity, order, amount) against an expected transaction. Re-scoring v1 left the
  result at 26/28, so the bug was real but no result changed. Regression tests now pin it.
- **Rules in the prompt also covered budgets, the agent could retry after a "no", and the audit said
  "approved" before anything ran.** All three moved into code (`over_task_budget`, `denied_earlier`,
  `executed`), each with tests.
- **No real users yet,** so the approval UX (how much context to show, how quickly people approve)
  is untested.

## What I'd do next
(The exec version, with metrics, rollout gates and regulatory mapping, is in [PRODUCT_MEMO.md](PRODUCT_MEMO.md).)

1. A/B test the approval card with about 20 users: show the reason and the rule vs. just the
   amount. Measure approval time and wrong approvals.
2. Learned mandates: suggest an auto limit from the user's own history, then use the frontier
   chart to show the trade-off of each limit.
3. Real rails: Shopify UCP, the Swiggy MCP, and Razorpay with live mandates (UPI Reserve Pay).
4. Calibrate an LLM judge against human labels (κ ≥ 0.7) to grade the cases the code can't judge.

## How it was built
I built it in about two days with a multi-agent "software factory":
- I wrote the contracts and acted as orchestrator.
- Builder agents worked in parallel git worktrees, each limited to its own files.
- A read-only reviewer agent gated every merge. It caught 5 money bugs before merge:
  - a NaN refund bypass;
  - float money;
  - mislabelled benchmark tasks;
  - an approval race;
  - missing host checks.
