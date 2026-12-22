# Product strategy

*A working hypothesis, not a validated plan: there are no customer interviews or revenue yet. Market facts are
from public sources, dated, and should be re-checked before relying on them.*

## First use case: AI refund governance for customer-support teams
*Hypotheses, written to be tested in discovery and a pilot. No customer has been interviewed and none is claimed.*

| Question | Answer (hypothesis) |
|---|---|
| **First customer** | A consumer brand or marketplace in India whose support team already uses, or is piloting, an AI agent or a helpdesk bot that can issue refunds, credits or replacements |
| **Economic buyer** | The head of customer support or CX operations, who owns refund leakage and agent productivity; finance (refund controls) and risk sign off |
| **Problem** | They want the bot to resolve refund tickets end to end, but today either a human checks every refund (slow, costly) or the bot has a blanket limit and nothing else (leaks: refunds on orders with no problem, more than the damaged item cost, refunds for a different order) |
| **Why they adopt** | To raise the share of refunds the bot can finish alone without raising leakage, with a record that finance and disputes accept |
| **Why approvals alone aren't enough** | A person asked too often approves without reading. On the v1 replay, approving every request let ₹3,534 through inside the limits. The ₹240 incident was under the auto limit, so no one was asked at all. The controls that held were checks in code: the store's own record, the request's stated order and amount, hard limits |
| **Entry strategy** | Shadow mode first: no change to what the bot does, just a report of what Mandate would have allowed, asked or blocked on real tickets |
| **First use case** | Refunds, credits and replacements under a fixed amount (for example ₹5,000), on orders in one category |
| **What stays deterministic** | Hard and daily limits; per-order caps (never more back than was paid); the order's own record (no recorded problem, no money); the request's named order, items and amount; duplicate and repeat-after-denial rules; freeze. The model may draft the reply and pick the remedy; it never decides whether money moves |
| **Integration** | One function call in front of the existing refund API, or the gated MCP server in place of the raw refund tools. Approvals into the tool the team already uses (helpdesk or Slack) via a webhook. The order system is read for the record check |
| **ROI (assumption, to measure)** | Value = (refunds the bot now finishes alone × handling cost per refund) + (leakage stopped) − (approval time added). Every term is measured in the pilot's shadow phase; none is estimated here |
| **Production dependencies** | Persistent storage and backups for the ledger; identity and roles for approvers; idempotency keys from the refund provider; the merchant's real order and refund records; data residency for payment data; a security review; a legal view on liability for agent-initiated refunds |
| **Safe pilot** | [PILOT_PROPOSAL.md](PILOT_PROPOSAL.md): historical replay, then shadow mode, then a small sandbox with real policies, each with exit and rollback criteria |

**TrustCart stays** as evidence that the same gate generalises: a shopping agent spending a user's money uses the
same policy engine, approvals and audit as the refund agent. It is not the first market.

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
