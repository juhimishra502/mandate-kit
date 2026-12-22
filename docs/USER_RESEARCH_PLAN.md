# User research plan

*Nothing below has been run. No participant, quote or finding exists yet, and none is claimed. Invitations have not
been sent.*

Two studies, in this order:
1. **A 15-minute moderated usability study** (this page, the [script](USABILITY_TEST_SCRIPT.md) and the
   [note sheet](FEEDBACK_TEMPLATE.md)): can people understand, trust and correctly use the controls?
2. **The approval-card experiment** ([experiment design](EXPERIMENT_DESIGN.md)): does showing context on the
   approval card reduce wrong approvals? It needs about 240 participants, so it runs only if study 1 holds up.

## What we want to learn
| Question | Why it matters | Measured by |
|---|---|---|
| Do people understand what Mandate does from the first screen? | The tour has to land in about 15 seconds | Task 1 answer, scored against a rubric |
| Can they tell a good approval from a bad one? | Approval fatigue is the main residual risk | Tasks 3 and 4: right or wrong decision, confidence |
| Do they understand what a limit stops and what it only asks about? | Hard limits vs approvals is the core idea | Task 5 answer |
| Can they find out what happened to a payment? | Disputes and audits depend on it | Task 6 completion and time |
| Do they trust the ledger over the agent's words? | The tc-18 failure: the agent said "not placed" after paying | Task 7 answer |
| Would they let an agent spend for them, and up to how much? | The product's reason to exist | Closing questions |

## Participants
5–10 people, at least one from each group. Recruited from my own network; no paid panel (₹0 budget).

| Group | Why | Target |
|---|---|---|
| Product managers | Would specify and ship this | 2 |
| Finance or operations | Own approval matrices and reconciliation | 2 |
| Customer-support leads or agents | The first use case is refund governance | 2 |
| AI or software engineers | Would integrate it; will probe the claims | 1–2 |
| Online shoppers (no work tie) | The person whose money it is | 1–2 |

**Exclude:** anyone who worked on Mandate, and anyone who has seen a walkthrough of it. Five sessions usually surface
the most serious usability problems; beyond ten, a study this size adds little.

## Format
- **15 minutes, one person, video call or in person.** Shared screen on the public demo
  (`https://juhimishra.netlify.app/mandate/`), with the participant driving and thinking aloud.
- **No recording by default.** The moderator takes notes in the [note sheet](FEEDBACK_TEMPLATE.md). If a participant
  agrees to a recording, it stays on the moderator's laptop and is deleted once the notes are written.
- **Seven tasks**, in the [script](USABILITY_TEST_SCRIPT.md). Every task uses the guided demo, the disputes or the
  evaluation pages, so no session depends on the free AI quota.
- **Before each session:** open the demo a minute or two early so the server is awake, and reset the sandbox
  (Policies → Reset my sandbox) so every participant starts from the default policy.

## What is captured, per participant
- Completion of each task (done / done with help / not done) and time on task.
- Points of confusion, in the participant's words.
- Approval decisions on tasks 3 and 4, and confidence in each (1–5).
- Trust in the product's account of what happened (1–5).
- Willingness to delegate spending: up to what amount, and for what.
- Understanding of restrictions: can they say what a hard limit does that an approval doesn't?
- Free-form notes.

## Privacy
- **Participant codes only** (P1, P2…). Names and contact details stay in the moderator's own contacts, never in
  the notes.
- **Notes stay private.** Completed sheets go in `local/research/`, which is git-ignored and never published. Only an
  aggregated, anonymised summary may be published, and only with participants' consent.
- **The demo collects nothing personal.** The sandbox uses an anonymous cookie, deletes its data after 24 hours, and
  counts events without ids, IP addresses or text.
- **Free feedback channel** for people who try the demo on their own: a reply to the invitation message, or an issue on
  the public GitHub repository (public by nature, and the invitation says so). No third-party form or tracking.

## Analysis
- One row per participant per task, in a spreadsheet kept in `local/research/`.
- Report counts, not percentages, below 20 people ("4 of 6 completed task 5").
- Group confusion notes into themes; a theme needs at least two participants to count.
- Give every problem a severity (blocks the task / slows it / cosmetic) and a proposed change.
- **Report what happened, including results that don't flatter the product.**

## Invitation draft (not sent)
> Subject: 15 minutes to try an AI-payments safety demo?
>
> Hi [name], I've built Mandate, a sandbox where AI agents shop and issue refunds with pretend money, inside limits
> enforced in code. I'm looking for people to try it for 15 minutes on a call and tell me where it's confusing.
> There's no right answer: if something doesn't make sense, that's a problem with the product, not with you.
>
> No real money, no account, nothing to install. I'll take notes but won't record unless you say it's fine, and I
> won't use your name anywhere.
>
> Would any of these times work? [times]
>
> Thanks, Juhi

## What the results will decide
- If most participants can't tell a hard limit from an approval (task 5), rework the policy page before adding features.
- If people approve the duplicate refund (task 4) with the current card, run the approval-card experiment before
  claiming the card helps.
- If people trust the agent's words over the ledger (task 7), make the ledger outcome more prominent still.
