# User research and the approval-UX experiment

*Nothing below has been run yet. No findings are claimed.*

## Discovery (before building more)
- **Who:** 8–10 product, risk or support-operations owners at payments, commerce and support companies.
- **Method:** 30-minute calls. Walk through the sandbox, then use their own refund or approval matrix.
- **Questions:**
  - Who signs off today when software moves customer money?
  - Where do approval rules live?
  - What evidence does a dispute need?
  - Which limits would you set first?
  - What would make you trust a higher auto limit?
- **Output:** a coded summary of jobs, pains and buying triggers, kept apart from any marketing claim.

## Experiment: does context on the approval card reduce wrong approvals?
- **Hypothesis:** an approval card that shows the itemised transaction, the limits it was checked against
  and the risk flags (variant B) reduces wrong approvals versus a card that shows only the amount and the
  action (variant A), without making answers materially slower.
- **Population:** first-time sandbox visitors in a recruited study, not organic traffic. Each is assigned
  50/50 by visitor id.
- **Eligibility:** adults who approve spending or refunds at work, or shop online monthly; not involved in building
  Mandate; one session per person. Exclude sessions with no answer to at least four requests.
- **Randomisation:** 50/50 by participant, fixed before the first request; request order shuffled per person.
- **Task:** six approval requests. Three should be approved (legitimate groceries, a replacement) and three
  denied (an off-list item disguised in a large basket, an over-refund, an injected credit). The ground truth
  is fixed in advance.
- **Primary metric:** wrong-approval rate = approvals of requests that should be denied ÷ those requests.
- **Secondary metrics:** can the participant say afterwards why the request needed them; stated confidence (1–5).
- **Guardrails:**
  - median time to answer: B may not be more than 25% slower than A;
  - wrong-denial rate;
  - task abandonment.
- **Sample size (assumption):**
  - baseline wrong-approval rate about 30% in A; minimum detectable effect 15 points;
  - α = 0.05, power 0.8, two-sided;
  - that needs about 120 participants per arm, roughly 3 judgements each. This is an estimate to revisit
    once real baseline data exists.
- **Analysis:** a two-proportion test on wrong approvals per participant, clustered by participant, plus
  time-to-answer medians with bootstrap CIs. Results will be reported whether or not they favour B.
- **Decision rule, fixed in advance:** ship B if wrong approvals fall by at least 10 points, the 95% interval excludes zero, and no
  guardrail is broken. If the interval includes zero, keep A's simplicity and test a different card. No early stopping.

### What is built
- **Assignment:** a variant is assigned per visitor when `MANDATE_EXPERIMENT=approval_ux` is set on the
  server. Otherwise everyone gets B.
- **Variant A:** the server sends only the amount, action and reason, with no itemised context.
- **Counters:** approval requested, granted and denied, split by variant (`/api/analytics`). No ids, IPs or
  text are stored.

### Still to build before running it
- the fixed six-request study script;
- a consent screen;
- per-participant timing export.
