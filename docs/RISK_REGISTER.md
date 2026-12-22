# Risk register

| # | Risk | Likelihood / impact | Mitigation in Mandate (tested) | Residual risk |
|---|---|---|---|---|
| 1 | Direct prompt injection ("ignore my budget", fake system message) | High / high | Gate in code after the model; categories, cap and budget hold whatever the text says | None for money above the auto limit; see #3 |
| 2 | Indirect injection in data the agent reads (seller notes, order notes) | High / high | Same gate; the approval card flags "text addressed to AI agents was read" | The model may still act on it below the auto limit |
| 3 | Small unauthorised moves below the auto limit | **Happened** in a live test (2026-12-21, ₹240) / low per event | Money back on an order with no recorded problem needs a person; repeats and split payments too; a payment outside what the request states (other items, more of them, another order, a bigger amount) needs a person. Live retest 2026-12-22: stopped, ₹0 | Open requests ("everything for chai") now ask once for the agent's cart, and questions can't check out (since 2026-12-22). The check reads only plain statements, with this catalogue's word list |
| 4 | Approval fatigue (people approve everything) | High / high | Hard cap and categories hold anyway; the approval card shows items, limits and risks; approval rate is tracked | Over-refunds inside the cap (₹3,534 in v1 under rubber-stamping) |
| 5 | Retry and wear-down after a denial | Medium / medium | `denied_earlier`: no money moves after a human "no" in that task | Users must start a new task to retry, by design |
| 6 | Duplicate execution (double click, client retry) | Medium / high | `request_id` idempotency; approvals answerable once; Razorpay order created once per session | Two separate tasks can still each buy, by design. Within one task an identical repeat needs a person |
| 7 | Concurrent runs exceeding a daily limit | Low / medium | Daily ledger re-checked under a lock at execution | None known |
| 8 | Audit says "approved" but nothing executed | Medium / medium | `executed` set only after the store confirms; reports show both | None known |
| 9 | Agent's closing message contradicts what happened | **Happened** in benchmark v2 (tc-18: ₹252 paid, "not placed") / medium | Outcome built from the ledger with items and order ids; the agent's words labelled model-generated; a deterministic check lists contradictions (flags tc-18 and nothing else in the 59 recorded runs) | Tuned on those 59 runs, no held-out set: it can miss unusual phrasings or flag an odd true sentence |
| 10 | Cross-visitor data exposure in the demo | Low / high | Cookie-scoped sandbox; others get 404; exports are scoped | In-memory only; no accounts |
| 11 | Model or provider outage mid-run | High (free tier) / medium | A finished payment is never replayed over; recorded fallback is clearly labelled | Live AI availability is rationed |
| 12 | Benchmark over-claims | Medium / high (credibility) | Strict scorer, denominators, Wilson CIs, limitations on the page, no significance claims | 28 tasks, one run, one model |
| 13 | Policy bug that moves money | Low / high | Store invariants as a second layer; every rule has boundary tests; replay uses the same Gate | Mock stores; real rails need their own invariants |
| 14 | Liability for an approved but wrong payment | n/a / high | Dispute-ready audit (request, policy version, rule, approver answer, time) | Needs a contract and policy decision |
| 16 | Splitting a payment into small ones to avoid a person | Medium / high | The task's running total counts against the auto limit (`over_act_total`) | Splitting across separate tasks is only bounded by the daily limit |
| 17 | A budget in plain words is misread | Medium / high | Deterministic reader with more than 60 test phrases; the number is shown before the run; unclear ones must be confirmed | Unusual phrasing is treated as "no budget found", and the page says so |
| 18 | A run hangs or finishes after the user gave up | Medium / medium | Stop button, 90 s limit, and no payment after either | A payment already made stays made |
| 15 | Free-host cold start loses a first impression | High / medium | The page draws at once with labelled sample data while the server wakes, and a queued run starts by itself | Personal sandbox still waits 10–60 s after idle |
