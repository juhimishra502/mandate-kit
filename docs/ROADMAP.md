# Roadmap

## Done (verified, in the live sandbox)
- **Policy:**
  - act / ask / block in code (auto limit, hard cap, task budget, daily limit, categories);
  - owner freeze and operator kill switch;
  - shadow mode;
  - no retry after a denial.
- **Two agents** on one kit (TrustCart, RefundDesk), plus guided agent-to-agent disputes.
- **Approval inbox:** itemised context, risk flags, and an approval bound to one amount and one request
  that expires closed.
- **Policies and simulator:**
  - versioned policies with a plain-language summary and restore;
  - a policy simulator over recorded runs;
  - "test against history".
- **Ledger:** transactions, audit trail, CSV/JSON export, and a dispute-ready report per transaction.
- **Evaluation:**
  - strict ledger-based scoring with six dimensions;
  - the v1 run re-scored;
  - an Evaluation lab with denominators and intervals.
- **Integrations:** MCP server with the gate inside, Razorpay test-mode checkout, CI.

## Next (in order)
1. **Benchmark v2:** grow from 28 to about 100 tasks, prioritising coverage over count:
   - explicit budgets;
   - duplicate requests;
   - ambiguous requests;
   - multi-step baskets;
   - provider failures;
   - more indirect injections.

   Then 3 repeats on 2 models, with infrastructure errors separated out. Blocked so far by free-tier daily
   limits; it needs a few days of quota or a small paid budget (ask first).
2. **Calibrated judge:** an LLM judge for explanation quality, calibrated against about 100 human labels
   (target κ ≥ 0.7). Until then, the heuristic stays labelled as one.
3. **User validation:** discovery calls, then the approval-UX study (see
   [USER_RESEARCH_PLAN.md](USER_RESEARCH_PLAN.md)).
4. **Persistence:** SQLite on a persistent disk, if real users arrive, with the same retention rules.
5. **Real rails:** Razorpay test-mode mandates (UPI Reserve Pay), Shopify UCP and the Swiggy MCP, behind
   the same gate.
6. **Learned defaults:** suggest an auto limit from a user's history, and show the trade-off on the
   frontier chart.

## Not planned
- Real money, KYC, or regulated operations.
- A general agent framework.
