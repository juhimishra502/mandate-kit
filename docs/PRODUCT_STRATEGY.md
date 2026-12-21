# Product strategy

*A working hypothesis, not a validated plan: there are no customer interviews or revenue yet. Market facts are
from public sources, dated, and should be re-checked before relying on them.*

## Positioning
**Mandate is the control layer that decides how far an AI agent can go with someone else's money: allowed,
asked, or blocked, in code, with proof it holds.**

## Target customer
- **Buyer:** the product or risk owner at a payments, commerce or support company who has to sign off on
  "the agent may move money". Examples: a PSP launching agentic checkout, a marketplace adding an AI shopping
  assistant, a support platform letting bots refund.
- **Users:** principals (shoppers, merchants), approvers, and the investigators who handle disputes.

## Why now
- **Payment networks and PSPs are shipping rails for agents to pay.** Examples: Stripe's agent toolkits,
  Visa's Trusted Agent Protocol, Mastercard Agent Pay.
- **India is extending the same idea to UPI.** NPCI is reported to be working on agentic payments on UPI,
  with user-set limits.
- **Regulators already think in mandates.** RBI e-mandates and UPI Circle are mandate-shaped controls, with
  per-transaction caps and delegation. The [product memo](PRODUCT_MEMO.md) has the dated sources.
- **The blocker is trust, not capability.** Teams can't yet show that guardrails hold under attack.

## Alternatives and how Mandate differs
| Alternative | What it does | Gap Mandate fills |
|---|---|---|
| Rules in the system prompt | Cheap and flexible | Not enforceable: on the v1 benchmark it would have let ₹99,980 move unsafely |
| A plain "ask above ₹X" threshold | Simple human-in-the-loop | Only as safe as the human's attention. Under approval fatigue it leaks everything |
| Network-level agent tokens (per-merchant, per-amount) | Strong for card payments | Doesn't cover refunds, credits or replacements, or what the agent buys |
| Fraud and risk engines (Radar-style rules and scores) | Score transactions for fraud | Built for fraudsters, not for a trusted agent being manipulated; no notion of the principal's mandate per task |
| Agent observability and eval platforms | Traces, evals, dashboards | Observe after the fact; they don't stop the call |

**Differentiation:**
- **Enforcement and evidence in one place:** the same gate runs in production, in the simulator and in
  the benchmark.
- **Per-task mandates:** a budget in plain words becomes a hard limit.
- **A dispute-ready audit trail.**
- **The friction-vs-risk trade-off is measured, not asserted.**

## Adoption: the questions a buyer asks
| Question | Answer today |
|---|---|
| Who pays? | The team accountable for agent payments (hypothesis: product or risk at a PSP, marketplace or support platform). Not the shopper |
| Smallest version worth paying for? | One flow, for example refunds under ₹5,000: the gate, an approval inbox and an exportable record |
| How does it fit in? | A function call in front of the existing payment or refund call, or an MCP server the agent uses instead of the raw tools. No change to the payment provider |
| What does adoption cost? | Not measured. Expected work: map each money action to an amount and category, set limits, connect approvals to an identity system, then run in shadow mode |
| How do we know it's worth it? | Shadow mode on their own traffic: what it would have stopped, how often it would have asked, and whether a reviewer agrees |
| Who shouldn't buy it? | Teams whose agents only recommend, or whose payment rail already limits the only action the agent can take |
| What if a payment network builds this? | Likely for card and UPI payments. Refunds, credits and replacements happen inside the merchant, where a network has no view. That is the narrower, safer bet |
| What's missing before production? | See "Before real money" in [ARCHITECTURE.md](ARCHITECTURE.md) |

## Business model hypotheses (to test, not claims)
| Hypothesis | How to test |
|---|---|
| Sold to platforms (PSPs, marketplaces, support suites) as an SDK plus a hosted control plane | 10 discovery calls with product and risk owners: do they budget for it, and who owns it? |
| Usage-based pricing per governed money action, with a floor | Price-sensitivity questions in discovery, and a willingness-to-pay ladder |
| Open-source gate as the adoption wedge; paid simulator, audit retention and approvals UI | Watch for adoption of the open kit (stars, installs) before building paid tiers |

## Unit economics assumptions
- **Gate cost:** the gate is a pure function. Its compute cost per decision is negligible next to the model
  call.
- **Model cost:** about 3,200 tokens per task, measured on the v1 benchmark. Cost per successful task is
  tokens × the price ÷ accuracy. The demo runs on the free tier, so its cash cost is ₹0.
- **Hosting:** the sandbox runs on the free plan at ₹0. A production control plane would need persistent
  storage and HA, which haven't been costed yet.

## Regulatory considerations
- **The mapping to RBI and NPCI controls is an analogy, not compliance.** Mandate has no regulatory
  approval and claims none.
- **Production would need more:**
  - data localisation for payment data;
  - consent records;
  - grievance-redressal timelines;
  - dispute and chargeback evidence standards;
  - legal review of who is liable for agent-initiated payments.
