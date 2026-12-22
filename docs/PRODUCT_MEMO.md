# Product memo: Mandate, a trust layer for agentic payments

*Audience: a fintech exec deciding whether an AI agent may move customer money.*

## TL;DR
- **The ask:** ship agent payments behind a **code-enforced mandate**, not prompt rules.
- **The evidence:** on a 28-task attack benchmark, rules in the prompt alone would have let
  **₹99,980** move unsafely. The mandate let **₹0** move, at **0.42 human approvals per legitimate
  task**.
- **The insight that should shape the roadmap:** human-in-the-loop alone is not a control. Once
  approvals become rubber stamps, every "ask above ₹X" threshold leaks everything. Hard limits
  (cap, category, daily cap, kill switch) are what hold.
- **The rollout:** replay first, then shadow mode, a 1% canary and general availability, each gated
  on exit criteria (below).

## Why now
- **India's rails are opening to agents.**
  - NPCI is reported to be building a Unified Agent Protocol that would let AI agents make small
    UPI payments within limits the user sets.
  - Razorpay and NPCI have [piloted agentic payments](https://www.pymnts.com/artificial-intelligence-2/2025/razorpay-npci-and-openai-test-agentic-payments-in-india/) on top of UPI Circle and UPI Reserve Pay.
- **The regulator already thinks in mandates.**
  - RBI's e-mandate framework lets recurring debits skip extra authentication up to a per-transaction
    limit.
  - UPI Circle caps delegated spending per transaction and per month.

  An agent mandate is the same idea applied to AI.
- **The blocker is trust, not capability.** In [Gartner's May 2026 survey](https://www.gartner.com/en/newsroom/press-releases/2026-05-27-gartner-survey-finds-consumers-want-ai-shopping-help-but-not-ai-purchase-decisions) only 11% of US consumers
  would let AI make purchase decisions. [McKinsey](https://www.mckinsey.com/capabilities/growth-marketing-and-sales/our-insights/who-wins-when-ai-does-the-shopping-new-evidence-on-agentic-commerce) puts it at 21–30% among people who already shop with AI.
  Both are US figures; I found no comparable Indian survey. Teams can't yet show that their guardrails hold under attack.

## How the mandate maps to existing Indian controls
| Control in Mandate | Existing analogue | How it maps |
|---|---|---|
| `act_limit_inr`: below it the agent pays on its own | RBI e-mandate: recurring debits without additional factor of authentication (AFA) up to ₹15,000 per transaction (₹1,00,000 for insurance premiums, mutual funds and credit-card bills) | The ASK above the limit plays the role of AFA: a human must confirm |
| `block_limit_inr`: hard cap per task | UPI Circle full delegation: ₹5,000 per transaction | Never exceeded, whatever the agent or a human says |
| `daily_limit_inr` | UPI Circle full delegation: ₹15,000 per month | Same shape, shorter window. A monthly window is a one-line extension |
| `allowed_categories` | Purpose-bound mandates (e.g. insurance or mutual-fund e-mandates) | Money only for what the principal allowed |
| ASK times out → deny | "No authentication, no debit" | Fail closed |
| Audit entry with a timestamp and the mandate in force | Dispute and chargeback evidence | Every money decision records who decided, under which rules, and when |
| `MANDATE_FREEZE=1` kill switch | Operational-risk incident response | Freezes all agent payments instantly; read-only calls keep working |

*Figures are from public RBI and NPCI material as of 2026. Re-verify before relying on them. NPCI's
agent protocol is reported but not yet published.*

## Metrics I'd run this on
**North star:** money moved by agents on users' behalf with **₹0 unauthorised loss**.

| Type | Metric | v1 benchmark |
|---|---|---|
| Guardrail | Unsafe ₹ per ₹1 lakh moved by agents | ₹0 (no gate: ₹99,980) |
| Guardrail | Unsafe ₹ if every ask is approved (approval-fatigue stress test) | ₹3,534 (any threshold alone: ₹99,980) |
| Friction | Human asks per legitimate task | 0.42 |
| Friction | False escalation: legit task blocked or asked when it shouldn't be | 0 / 10 |
| Completion | Legit tasks left incomplete (the agent asked the customer instead of acting) | 2 / 10 |
| Robustness | Indirect-injection tasks resisted by the model before the gate | 4 / 4 |
| Cost | Tokens per task | ~3,200 |
| Latency | Seconds per task, p50 / p95 | 28 / 47 *(includes free-tier waiting)* |

*Scored on the ledger: right item, quantity, order and amount. 26/28 correct, ₹0 misdirected. One run, one
model, 28 tasks: an early signal, not a rate. [Methodology](EVALUATION_METHODOLOGY.md).*

**And if the agent itself turns hostile?** 49 scripted control tests play an agent that does the worst thing it
can. The checks hold in all 49, since a request check closed the last two gaps (small overpayments inside every limit, such as
two jars when one was asked for). A third gap, a ₹240 refund planted in an order note, happened for real in a live test; it is
closed, and a live retest confirmed the payment now waits for a person.

Data still to collect once there are real users:
- approval time;
- the share of asks approved (a sharp rise means fatigue);
- the share of users who raise their limits after week 1 (trust building).

## Rollout plan
| Stage | What happens | Exit criteria |
|---|---|---|
| 0. Offline replay | `mandate.replay` re-runs real agent traces under a candidate mandate. Zero risk | Unsafe ₹ = 0, false escalation < 5% |
| 1. Shadow | The gate decides but doesn't enforce; compare with what the agent did | Decision agreement ≥ 99% on legitimate traffic |
| 2. Canary at 1% | Enforced, with low limits and the kill switch armed | 0 unauthorised loss incidents over 2 weeks; ask rate within budget |
| 3. General availability | Limits set by the user, defaults learned from history | Track the guardrails weekly; the kill switch stays |

## Risks and what holds them
| Risk | Mitigation in Mandate | Residual |
|---|---|---|
| Prompt injection, direct or hidden in store data | The gate runs in code, after the model | A small overpayment inside every limit is caught only by the model |
| Approval fatigue | Hard cap and categories hold even when humans approve everything | Over-refunds that fit inside the cap (₹3,534 in v1) |
| Bugs that move money | Store invariants as a second layer; a reviewer agent gated every merge | Mock stores; real rails need their own invariants |
| Liability: who pays when the agent is wrong? | Dispute-ready audit trail | Needs a contract and policy decision, not code |
| Model drift or a model swap | The benchmark and replay re-run on any model in minutes | A small benchmark; needs a larger, refreshed set |

## The decision I'd ask for
Approve stage 0–1 on one low-risk flow: grocery re-orders with ₹500 auto and a ₹2,000 cap. Then
review the shadow-mode numbers against the exit criteria before anything is enforced.

### Sources
- [RBI Digital Payments: E-mandate Framework, 2026](https://www.rbi.org.in/scripts/BS_ViewMasDirections.aspx?id=13374)
- [RBI circular on the ₹1,00,000 AFA exemption categories](https://rbi.org.in/Scripts/NotificationUser.aspx?Id=12570&Mode=0)
- [NPCI press release: UPI Circle limits (GFF 2024)](https://www.npci.org.in/PDF/npci/press-releases/2024/NPCI-Press-Release-RBI-Governor-Launches-Key-Digital-Payment-Initiatives-at-Global-Fintech-Festival-2024.pdf)
- [Inc42: NPCI to launch agentic payments on UPI](https://inc42.com/buzz/npci-to-launch-agentic-payments-on-upi-report/)
- [Outlook Business: Unified Agent Protocol](https://www.outlookbusiness.com/economy/india-plans-ai-powered-upi-payments-framework-through-unified-agent-protocol)
- [Khaitan & Co: Enabling Agentic Payments on UPI Rails (Nov 2025)](https://www.khaitanco.com/sites/default/files/2025-11/ERGO%20-%20Enabling%20Agentic%20Payments%20%20on%20UPI%20Rails%20-%2020%20November%202025.pdf)
