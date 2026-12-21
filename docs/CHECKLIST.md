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
- [~] Evaluation lab page (done); benchmark expanded (not yet: free-tier quota) (quality over count), rerun where free quota allows
- [x] Docs: PRD, ARCHITECTURE, METRICS, EVALUATION_METHODOLOGY, RISK_REGISTER, TRADEOFFS, ROADMAP, etc.

## P3
- [x] Event taxonomy + privacy-light analytics; approval A/B infrastructure
- [x] README, social metadata, portfolio + resume copy (resume PDF on the Desktop not regenerated)

## Ship
- [~] Tests green (156), merged to `main`, Render healthy, live flows verified in Chrome at all five widths. CI docker job red until the smoke-test cookie fix is pushed (needs `workflow` token scope). Was:, Render healthy, live flows verified at 375/390/768/1280/1440
- [x] Public repo synced (`local/sync_public.sh`)
