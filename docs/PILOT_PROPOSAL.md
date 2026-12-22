# Pilot proposal: refund governance for a support team

*A proposal for a first design partner. No pilot has run, no partner is signed, and every number below is a placeholder
to agree with the partner, not a result.*

## Goal
Find out, on the partner's own tickets, whether Mandate lets their AI support agent finish more refunds on its own
without raising refund leakage, and whether finance accepts its record as evidence.

## Scope
- **One flow:** refunds, store credits and replacements on delivered orders, under an amount the partner chooses.
- **One team,** one channel (for example chat support).
- **No new payment rails.** Mandate sits in front of the partner's existing refund call.

## Phases
| Phase | What happens | Money at risk | Exit criteria to move on |
|---|---|---|---|
| **0. Policy setup (week 1)** | Write the partner's refund rules as a Mandate policy: auto limit, hard limit, daily limit, categories, which order states allow money back. Review it with support, finance and risk | None | All three sign off the written policy |
| **1. Historical replay (weeks 1–2)** | Replay a sample of past refund tickets (anonymised) through the gate. Compare its decisions with what humans actually did | None | The partner reviews every case where Mandate disagrees with the human outcome and agrees the rules are right, or the rules are changed |
| **2. Shadow mode (weeks 3–6)** | Live tickets; the bot works as today. Mandate logs what it would have allowed, asked or blocked, and never interrupts anyone | None beyond today's | Agreed thresholds for the share that would be asked, and no "would allow" that a reviewer calls wrong |
| **3. Enforced sandbox (weeks 7–10)** | Mandate enforces on a small share of tickets (for example one queue), with approvals routed to named team leads | Bounded by the hard and daily limits the partner sets | Success metrics below met; no rollback trigger hit |

## Approval workflow
- Approvals go to named team leads, in the tool they already use, with the full context: order, items, amounts, limits,
  risk flags and the customer's request.
- An approval is for one payment, expires closed, and can't be repeated after a denial in the same ticket.
- Emergency freeze: any lead can stop all agent refunds instantly; reading and replying keep working.

## Success metrics (targets to agree before phase 2)
| Metric | Definition |
|---|---|
| **Autonomous resolution** | Share of refund tickets the bot finishes without a person, under the policy |
| **Leakage** | Rupees refunded that a reviewer later judges not owed, per 1,000 tickets |
| **Approval load** | Approvals per 100 refund tickets, and median time to answer |
| **Wrong approvals** | Approved requests that a reviewer later judges should have been denied |
| **Record accepted** | Share of sampled refunds where finance accepts the Mandate record without extra evidence |
| **Disagreement** | Cases where the gate and a reviewer disagree, each one read and classified |

## Rollback criteria (any one triggers an immediate return to the previous phase)
- Any refund above the hard limit, or any money moved while frozen.
- A reviewer-confirmed wrong refund that the policy should have stopped.
- Approval load above the agreed ceiling for two consecutive days.
- Any incident of the ledger disagreeing with the refund provider's records.

Rollback is a configuration switch (enforce → shadow), tested before phase 3 starts.

## What the partner provides
- A read connection to order records (status, items, amounts) and the refund API, in a test environment first.
- A sample of anonymised past tickets for phase 1.
- Named approvers, and a finance reviewer for the record check.

## What this pilot cannot show
- Results on other teams, rails or amounts.
- Long-term behaviour of approvers (fatigue builds over months, not weeks).
- Anything about regulatory compliance. Mandate claims no regulatory approval or certification.
