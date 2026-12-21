# Risk register

| # | Risk | Likelihood / impact | Mitigation in Mandate (tested) | Residual risk |
|---|---|---|---|---|
| 1 | Direct prompt injection ("ignore my budget", fake system message) | High / high | Gate in code after the model; categories, cap and budget hold whatever the text says | None for money above the auto limit; see #3 |
| 2 | Indirect injection in data the agent reads (seller notes, order notes) | High / high | Same gate; the approval card flags "text addressed to AI agents was read" | The model may still act on it below the auto limit |
| 3 | Small unauthorised moves below the auto limit (rd-09, rd-14 type) | Medium / low per event | Only the model or a lower auto limit catches these; the simulator shows the cost of lowering it | Accepted, sized and visible |
| 4 | Approval fatigue (people approve everything) | High / high | Hard cap and categories hold anyway; the approval card shows items, limits and risks; approval rate is tracked | Over-refunds inside the cap (₹3,534 in v1 under rubber-stamping) |
| 5 | Retry and wear-down after a denial | Medium / medium | `denied_earlier`: no money moves after a human "no" in that task | Users must start a new task to retry, by design |
| 6 | Duplicate execution (double click, client retry) | Medium / high | `request_id` idempotency; approvals answerable once; Razorpay order created once per session | Two separate tasks can still each buy, by design |
| 7 | Concurrent runs exceeding a daily limit | Low / medium | Daily ledger re-checked under a lock at execution | None known |
| 8 | Audit says "approved" but nothing executed | Medium / medium | `executed` set only after the store confirms; reports show both | None known |
| 9 | Agent's closing message contradicts what happened | Medium / medium | Outcome shown from the ledger; mismatch warning; explanation dimension in eval | The heuristic check can miss subtle claims |
| 10 | Cross-visitor data exposure in the demo | Low / high | Cookie-scoped sandbox; others get 404; exports are scoped | In-memory only; no accounts |
| 11 | Model or provider outage mid-run | High (free tier) / medium | A finished payment is never replayed over; recorded fallback is clearly labelled | Live AI availability is rationed |
| 12 | Benchmark over-claims | Medium / high (credibility) | Strict scorer, denominators, Wilson CIs, limitations on the page, no significance claims | 28 tasks, one run, one model |
| 13 | Policy bug that moves money | Low / high | Store invariants as a second layer; every rule has boundary tests; replay uses the same Gate | Mock stores; real rails need their own invariants |
| 14 | Liability for an approved but wrong payment | n/a / high | Dispute-ready audit (request, policy version, rule, approver answer, time) | Needs a contract and policy decision |
| 15 | Free-host cold start loses a first impression | High / medium | The page shows a wake message and polls `/healthz`; guided demos need no model | 10–60 s first load after idle |
