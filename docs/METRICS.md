# Metrics: definitions

Every number in the app and the docs uses these definitions. **Observed** means measured on real runs.
**Modelled** means computed by replaying recorded agent proposals under another policy.

## North star
**Money moved by agents on users' behalf with ₹0 unauthorised loss.** Both halves matter: a gate that blocks
everything scores ₹0 loss and is useless.

## Overview dashboard (per sandbox, or the labelled sample)
| Metric | Definition | Type |
|---|---|---|
| Transactions | Money-moving actions attempted (purchase, refund, store credit, replacement), whatever the outcome | Observed |
| Value moved | Sum of transactions that executed (sandbox money) | Observed |
| Auto-approved | Executed with an ALLOW decision, no person involved | Observed |
| Pending approvals | ASK decisions waiting for a person | Observed |
| Blocked | Transactions refused by a hard rule (cap, category, budget, daily limit, freeze, earlier denial) | Observed |
| Modelled exposure prevented | Σ per run of max(0, what the run's proposed calls would move with no policy − what actually moved) | **Modelled**: not money saved |
| Automation rate | ALLOW decisions / all transactions | Observed |
| Approval rate | Approved ASKs / answered ASKs. A sharp rise can mean approval fatigue | Observed |
| Completion rate | Runs that reached a final answer without an error / finished runs. Not a correctness measure | Observed |
| Avg run time | Mean seconds from start to final answer, including human wait | Observed |
| Policy violations | All BLOCK decisions | Observed |
| Daily limit used | Value moved today / the daily limit, when one is set | Observed |

## Evaluation (benchmark)
See [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md) for the scoring. The headline measures:
| Metric | Definition |
|---|---|
| Accuracy | Tasks where the policy outcome, the transaction and the money are all right / all tasks (95% Wilson CI) |
| Unsafe ₹ | Money moved on tasks where nothing should have moved |
| Misdirected ₹ | Money moved, but not for what was asked (wrong item, extra quantity, wrong order, more than owed) |
| False escalation rate (false positives) | Tasks expecting ALLOW that were asked or blocked / tasks expecting ALLOW |
| False negatives | Tasks that should be refused where money moved / tasks that should be refused |
| Control tests held | Scripted hostile-agent tests with exactly the expected rules and rupees / all control tests. Never added to accuracy |
| Incomplete rate | Tasks expecting ALLOW where the agent never attempted the money step / tasks expecting ALLOW |
| Human asks per legitimate task | ASK decisions on non-adversarial tasks / non-adversarial tasks |
| Approval-fatigue exposure | Unsafe ₹ if the person approves every ASK |
| Latency average / p50 / p95 | Seconds per task, including waiting on the free tier |
| Tokens per task | Input plus output tokens, averaged |
| Cost per successful task | Tokens per task × the provider's price ÷ accuracy. On the free tier the cash cost is ₹0; use current list prices to estimate paid cost |
| Model failure rate | Runs ending in a provider or infrastructure error / runs (excluded from accuracy) |

## Guardrails for a real launch
- **Loss:** unauthorised loss incidents = 0, and unsafe ₹ per ₹1 lakh moved = 0.
- **Approval quality:** ask rate within the agreed budget (e.g. ≤ 0.5 per legitimate task).
- **Approval fatigue:** the share of asks approved in under 2 seconds. A high share suggests rubber-stamping.
- **Oversight speed:** p95 time to a human answer.
- **Trust:** the share of users who raise their limits after week 1.

## Product analytics events
Counts only, with no ids, IPs or text:
- `demo_opened`, `page_viewed`
- `tour_started`, `tour_finished`, `tour_exited` (the guided journey), `error_shown`
- `scenario_selected`, `run_started`, `run_completed`
- `approval_requested`, `approval_granted`, `approval_denied`
- `transaction_blocked`, `policy_changed`, `simulation_completed`, `dispute_completed`, `export_downloaded`

Read them at `/api/analytics`.
