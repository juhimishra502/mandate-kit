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
- **Money integrity:** budget reader with confirmation, anti-splitting, repeat detection, a daily total per agent, safe stop.
- **Integrations:** MCP server with the gate inside, Razorpay test-mode checkout, CI.

## Next (in order)
1. **Repeat the benchmark:** v1 (28) and v2 (31) have each run once on one model. Next is 3 repeats on 2 models, which
   needs a small paid budget, so that the numbers become rates with intervals worth quoting.
2. **Calibrated judge:** an LLM judge for explanation quality, calibrated against about 100 human labels
   (target κ ≥ 0.7). Until then, the heuristic stays labelled as one.
3. **User validation:** the 15-minute usability study ([USER_RESEARCH_PLAN.md](USER_RESEARCH_PLAN.md)), then the
   approval-card experiment ([EXPERIMENT_DESIGN.md](EXPERIMENT_DESIGN.md)), then a refund-governance design partner
   ([PILOT_PROPOSAL.md](PILOT_PROPOSAL.md)).
4. **Persistence:** SQLite on a persistent disk, if real users arrive, with the same retention rules.
5. **Real rails:** Razorpay test-mode mandates (UPI Reserve Pay), Shopify UCP and the Swiggy MCP, behind
   the same gate.
6. **Learned defaults:** suggest an auto limit from a user's history, and show the trade-off on the
   frontier chart.

## Not planned
- Real money, KYC, or regulated operations.
- A general agent framework.
