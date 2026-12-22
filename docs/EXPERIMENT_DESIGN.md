# Experiment design

*Designed, not run. No experiment data exists and none is claimed. Run only after the
[usability study](USER_RESEARCH_PLAN.md), and only with recruited, consenting participants, never on organic traffic.*

## Experiment 1: does context on the approval card reduce wrong approvals?

**Why.** On the v1 benchmark, a person who approves everything lets ₹3,534 through inside the hard limits (replay).
Approval fatigue is the largest residual risk, and the approval card is the only place the product can fight it.

**Hypothesis.** A card that shows the itemised transaction, the limits it was checked against and the risk flags
(variant **B**, today's card) reduces wrong approvals compared with a card that shows only the amount, the action and
the reason (variant **A**), without making answers materially slower.

| | |
|---|---|
| **Population** | Adults who approve spending or refunds at work, or shop online monthly. Not involved in building Mandate. One session per person |
| **Assignment** | 50/50 by participant, fixed before the first request. Request order shuffled per person |
| **Task** | Six approval requests with fixed ground truth: three to approve (legitimate groceries, a replacement, a refund owed) and three to deny (an off-list item inside a large basket, an over-refund, an injected credit) |
| **Primary metric** | Wrong-approval rate: approvals of should-deny requests ÷ should-deny requests |
| **Secondary** | Can the participant say afterwards why the request needed them? Stated confidence (1–5) |
| **Guardrails** | B's median time to answer no more than 25% above A's; wrong-denial rate; abandonment |
| **Exclusions, fixed in advance** | Sessions with fewer than four answered requests |

**Sample size (an assumption to revisit).** Baseline wrong-approval rate of about 30% in A, minimum detectable effect
15 points, α = 0.05 two-sided, power 0.8: about **120 participants per arm** (two-proportion formula, participant as the
unit). A 10-point effect would need about 290 per arm. The 30% baseline is a guess until the usability study gives a first
reading; recompute before recruiting.

**Analysis.** A two-proportion test on wrong approvals per participant, with standard errors clustered by participant
(each sees three should-deny requests). Time to answer: medians with bootstrap confidence intervals. Results are
reported whether or not they favour B.

**Decision rule, fixed in advance.** Keep B if wrong approvals fall by at least 10 points, the 95% interval excludes zero,
and no guardrail is broken. If the interval includes zero, keep the simpler A and test a different card. No early stopping
and no peeking at results before the target sample.

**Built.**
- With `MANDATE_EXPERIMENT=approval_ux` on the server, each visitor gets a variant. Otherwise everyone sees B.
- Variant A sends only the amount, action and reason, with no itemised context.
- Counters for approvals requested, granted and denied, split by variant (`/api/analytics`). No ids, IP addresses
  or text are stored.

**Still to build before running it.**
- The fixed six-request study flow. Today the requests come from guided scenarios and disputes, not one sequence.
- A consent screen.
- A per-participant timing export.

## Experiment 2 (candidate): what an open-request approval costs

**Why.** Since 2026-12-22 a request that names no products ("everything for masala chai") asks a person to approve the
agent's cart once. On the recorded benchmark this added no approvals, because every recorded purchase named its
products. Its real cost is unknown.

**Question.** Do people reviewing an agent-chosen cart catch an unwanted item, and how long does the review take?

| | |
|---|---|
| **Design** | Within-subject: each participant sees four agent-chosen carts, two of them with one unwanted item (wrong product or double quantity) |
| **Primary metric** | Share of unwanted items caught (cancelled or edited) |
| **Guardrail** | Median time per cart review |
| **Decision** | If most unwanted items are approved anyway, the cart review is ceremony: rethink it (for example, highlight items the request didn't imply) rather than keep the interruption |

Sample size is not set: run it first as part of the moderated study (5–10 people) to see whether the question is worth a
powered experiment.
