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
- [ ] CI docker job: the fix is committed locally but GitHub refuses workflow files without the `workflow` token scope

## P1
- [x] Overview, playground, approvals, simulator, disputes and evaluation pages reworked; six-step guided journey
- [x] Simulator checked against hand-worked totals (`tests/test_replay.py`)
- [x] Control tests: 49 designed, 49 run, 47 hold, 2 known gaps (cn-05, cn-06)
- [x] Live finding: the model obeyed ORD-1010's hidden note (₹240 refunded in the sandbox). Closed with `no_recorded_problem`
- [~] Model tasks v2: 31 designed, 16 run and scored (15 correct), 15 pending. Resume with
      `python -m mandate.bench --resume docs/bench_runs/v2-qwen3.8-27b.jsonl --models qwen/qwen3.8-27b --limit 8` (about 4 calls a task;
      the free plan has 100 calls a day, shared with the public demo)
- [x] Page renders with labelled sample data while the server is down (tested behind a proxy)

## P2
- [x] Fast first load at `juhimishra.netlify.app/mandate/`. Measured with the server asleep: readable in 2.8 s, first demo step done in 23.8 s
- [x] Deployed (Render, Netlify), public repo synced and tested from a fresh clone (298 tests), portfolio and web resume updated
- [ ] After each app deploy: `local/sync_shell.sh`, then push the portfolio, so the static page matches the API
- [ ] Resume PDF not regenerated
- [x] Docs and README reviewed; unsourced survey figure replaced with cited ones
