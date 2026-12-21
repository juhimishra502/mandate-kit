# PRD: Mandate, a bounded-autonomy layer for agents that move money

*Status: sandbox MVP live (2026-12-21). Owner: Juhi Mishra. Audience: product, engineering, risk.*

## Problem
Agents now propose payments, refunds and credits. Today the rules sit in the system prompt, and the prompt
is exactly what an attacker (or a seller's listing, or an order note) writes into. Teams that want to ship
"the agent may pay" can't answer three questions with evidence:
1. **Guardrails:** what stops the agent from spending more, or on the wrong thing, than the principal allowed?
2. **The human's role:** when should a person be asked, and what exactly are they approving?
3. **Proof:** how do we know the guardrails hold, and what do they cost in friction?

## Users and jobs to be done
| User | Job | Today |
|---|---|---|
| Product or risk owner at a fintech or commerce company (the buyer) | "Let me ship agent payments with a rule I can explain to risk and legal, and a number that shows it holds." | Prompt rules, manual review, no measurement |
| Principal (shopper, or a merchant's support lead) | "Let the agent handle small things; ask me about big ones; never let it do certain things." | All-or-nothing: the agent can pay or it can't |
| Approver | "When asked, show me exactly what I'm approving and why it's unusual." | An amount and a button |
| Investigator (support, disputes) | "Reconstruct what happened, under which rules, and who said yes." | Logs scattered across services |

## Scope of this MVP
| In | Out (non-goals) |
|---|---|
| Act / ask / block policy in code: auto limit, hard cap, per-task budget, daily limit, categories, freeze, shadow mode | Real payment rails, real money, KYC |
| Two agents on one kit: buyer (TrustCart) and merchant (RefundDesk) | A general agent framework |
| Approval inbox with itemised context, risk flags and expiry | Multi-approver workflows, delegation chains |
| Versioned policies with restore and a plain-language summary | Org-level RBAC, policy-as-code repo sync |
| Ledger, audit trail, CSV/JSON export, dispute-ready report | Long-term storage, retention beyond 24 h |
| Policy simulator over recorded runs | Learning policies from data |
| Evaluation with a strict, ledger-based scorer | A calibrated LLM judge (roadmap) |
| Guided agent-to-agent disputes | Live two-model negotiation in the web app (CLI only) |

## Requirements (each one is implemented and tested)
1. Every money-moving tool call is decided in code before it executes. A prompt can't change the decision.
2. A per-task budget, stated in the request or set by the user, is enforced by the gate and shown before the
   run. It can only tighten the policy. If the wording is unclear, the user confirms the number first.
3. An approval covers one request, one amount, and expires closed. A hard block can't be approved.
4. After a human "no", the agent can't move money again in that task. Small payments in one task count together,
   and an identical repeat needs a person.
5. The outcome shown to the user comes from the ledger. If the agent's message disagrees with the ledger,
   the user is warned.
6. Every decision is reconstructable: the request, the proposed action, the policy version, the rule, the
   approval and the execution result.
7. Changing a policy creates a new version. Before saving, the user can test the change against recorded runs.
8. One visitor's sandbox is invisible to every other visitor.

## Success metrics
See [METRICS.md](METRICS.md).
- **North star:** money moved by agents on users' behalf with zero unauthorised loss.
- **Guardrails:** unsafe ₹ and misdirected ₹.
- **Friction:** human asks per legitimate task.
- **Completion:** legitimate tasks done correctly.

## Rollout
See [LAUNCH_PLAN.md](LAUNCH_PLAN.md): replay, then shadow mode, then a 1% canary, then general availability.
Each stage is gated on exit criteria.

## Open questions
- **Approval card design:** which context reduces wrong approvals without slowing people down? This is the
  planned A/B test in [USER_RESEARCH_PLAN.md](USER_RESEARCH_PLAN.md).
- **Default limits:** should they be learned from a user's history, and how do we explain a learned limit?
- **Liability:** who is liable when an approved agent payment turns out wrong? This needs a policy and
  contract decision, not code.
