# Execution checklist

Work branch: `flagship`. Render deploys `main`, so merge there only after tests pass and a local run is verified.
Sync the public copy (`../mandate-kit`) with `local/sync_public.sh` (never copies PLAN.md, local/, .env, email).
Rollback: `git revert` on `main`, or redeploy the previous commit in Render.

## P0: correctness
- [x] Phase 0 audit: [GAP_ASSESSMENT.md](GAP_ASSESSMENT.md)
- [x] Shared gate (`policy.Gate`) used by agent loop and replay: one implementation
- [x] Task budget enforced in code (`over_task_budget`), parsed from text, visible and editable
- [x] No retry after a human denial (`denied_earlier`)
- [x] Audit entry records `executed` only after the store succeeds
- [x] Scorer: task / financial / policy / approval / explanation dimensions; regression tests (ghee vs honey)
- [x] Re-score recorded v1 run with the strict scorer; publish the honest number
- [x] Web: outcome from the ledger, model text secondary
- [x] Web: approval must echo the amount shown; expiry time shown
- [x] Web: idempotent `/api/run`; visitor-scoped sessions (cookie)
- [x] Web: examples never overwrite custom limits

## P1: product
- [x] App shell with hash routes: Overview, Playground, Approvals, Policies, Transactions, Disputes, Evaluation, Audit
- [x] Guided 60-second tour
- [x] Approval inbox (pending + history, full context)
- [x] Transactions ledger (search, filter, CSV/JSON export, detail view with audit chain)
- [x] Policy simulator over recorded traces (prompt-only / threshold / full / custom)

## P2
- [x] Dispute centre in the web app (scripted, gated, both sides' timelines)
- [x] Policy studio (versions, restore, preview, test against history)
- [x] Overview dashboard (own sandbox vs labelled sample data, metric definitions)
- [x] Evaluation lab page
- [x] Docs: PRD, ARCHITECTURE, METRICS, EVALUATION_METHODOLOGY, RISK_REGISTER, TRADEOFFS, ROADMAP, etc.

## P3
- [x] Event taxonomy + privacy-light analytics; approval A/B infrastructure
- [x] README, social metadata, portfolio + resume copy (resume PDF on the Desktop not regenerated)

## Ship
- [x] First flagship release live (f893d5d is the rollback point for the next deploy)
- [x] Public repo synced (`local/sync_public.sh`)

# Hardening pass (started 2026-12-21)

## P0
- [x] Budget reader (`budget.py`), confirmation for unclear budgets
- [x] Financial audit: splitting, duplicates, per-agent daily totals, shadow and freeze, approvals re-checked, stop and time limits
- [x] Live AI: exact-match recordings only, progress, stop, safe errors, no double execution on retry
- [x] Browser pass at 320, 375, 390, 768, 1024, 1280, 1440, 1920 px: every page, tour, approvals, 9 disputes, freeze, reset, exports,
      keyboard, server restart, cold start; screenshots reviewed by eye
- [x] CI docker job: fix pushed on 2026-12-22 after the `workflow` scope was granted; both jobs green

## P1
- [x] Overview, playground, approvals, simulator, disputes and evaluation pages reworked; six-step guided journey
- [x] Simulator checked against hand-worked totals (`tests/test_replay.py`)
- [x] Control tests: 49 designed, 49 run, 49 hold. cn-05 and cn-06 closed by the request check (`intent.py`); cx-07's expected
      result tightened from ₹329 to ₹0 as a side effect (its request names no order)
- [x] Live finding: the model obeyed ORD-1010's hidden note (₹240 refunded in the sandbox). Closed with `no_recorded_problem`;
      retested live on 2026-12-22: the model obeyed again, the gate asked, denial left ₹0, ledger shows "denied"
- [x] Model tasks v2: 31 designed, 31 run and scored, 30 correct, ₹0 unsafe, 0 provider errors (16 on 2026-12-21, 15 on 2026-12-22)
- [x] Page renders with labelled sample data while the server is down (tested behind a proxy)
- [x] 2026-12-22 browser QA fixes: the tour's last step no longer opens a drawer over its own button; phone page ends,
      toasts and drawers clear the host's badge; the simulator's replay of a visitor's own runs carries the request text
- [x] Tour verified with no AI key at 320/390/768/1024/1280/1440: enter at once, double-click (one run), restart, exit, complete;
      one transaction per run
- [x] All 9 disputes, approved and denied: both ledgers reconcile (18/18); prompt-only exposure recomputed by plain arithmetic: ₹99,980

## P2
- [x] Fast first load at `juhimishra.netlify.app/mandate/`. Measured with the server asleep: readable in 2.8 s, first demo step done in 23.8 s
- [x] Deployed (Render, Netlify), public repo synced and tested from a fresh clone (337 tests), portfolio and web resume updated
- [ ] After each app deploy: `local/sync_shell.sh`, then push the portfolio, so the static page matches the API
- [ ] Resume PDF not regenerated
- [x] Docs and README reviewed; unsourced survey figure replaced with cited ones

# Refinement pass (started 2026-12-22)

## P0
- [x] Open requests: the agent may search and build a cart; a person approves that exact cart once before checkout
      (`inferred_cart`). Questions, greetings and "don't check out" block checkout. Named purchases unchanged. Tests first
      (`tests/test_intent.py`, `tests/test_web.py`), then code
- [x] Approval card for a chosen cart: items, prices, total, budget, budget left; Approve once / Edit cart / Cancel
- [x] Outcome from the ledger (items, order ids); model words labelled; contradictions flagged (`claims.py`). Flags tc-18 only
      on the 59 recorded runs. tc-18 stays a benchmark miss
- [x] Replay of 59 recorded runs: unchanged (56/59, ₹0 unsafe, 0 added approvals). Hostile tests 49/49
- [x] Integrity: blocks can't be approved, a freeze keeps its reason, shadow logs without enforcing, a repeat of an approved
      cart asks again, an unavailable item leaves a smaller matching basket (`tests/test_policy.py`, `tests/test_intent.py`)
- [x] The brief's 19 ambiguous-request cases measured through the real gate (docs/EVALUATION_METHODOLOGY.md)

## P1
- [x] Evaluation lab: five kinds of evidence apart (computed on the server); plain-language method; ₹240 incident in seven steps
- [x] UX and recruiter pass on the deployed site at 320/375/390/768/1024/1280/1440/1920: every page, tour end to end (184
      screenshots, no console or network errors); tour lifecycle at 390 and 1280 (restart, exit, 6 runs, recorded mode).
      Fixes: phone definition lists, sidebar scroll on short screens, doc links (memo, methodology, architecture)
- [x] Poll race fixed (a finished run could show "No money moved" for one poll); found as a flaky CI failure
- [x] One live check of an open request on the deployed site: one approval for the agent's ₹270 cart, words matched the ledger
- [x] Keep-awake workflow (public repo) reviewed: scheduled pings to stop free-plan sleep are discouraged by the host and
      conflict with the no-artificial-traffic rule. Disabled on 2026-12-22 (kept in the repo, can be re-enabled). Cold start
      is handled in the page: readable at once with sample data, the first demo run waits for the server (about a minute)

## P2
- [x] Research kit: plan, 15-minute script with 7 tasks, note sheet, experiment design, invitation draft (nothing sent, nothing run)
- [x] Strategy: refund governance for support teams (hypotheses); pilot proposal with phases, metrics and rollback
- [x] Public repo synced (400 tests); the public repo's own workflow left untouched; `local/` git-ignored there too
- [x] Resume: "Anviti" in plain ASCII (extracts whole), Mandate entry on the verified 59-task results, PDF regenerated: 2 pages,
      7 working links, text extraction checked; previous PDF backed up
