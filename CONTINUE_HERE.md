# CommunityHub: continue here

This is the short handoff for a new coding agent or a resumed Codex session. **Update it after every completed phase** so the next agent can start from verified state. Keep detailed commands, versions, and results in `docs/PHASE_RESULTS.md`; do not copy the whole log here.

## Read these sources in order

| File | Use |
| --- | --- |
| `CONTINUE_HERE.md` | Current state, next action, and collaboration rules |
| `README.md` | Commands to run the current application and tests |
| `docs/PHASE_RESULTS.md` | What actually passed, versions used, and known limits |
| `IMPLEMENTATION_PLAN.md` | Phases, API contract, data rules, acceptance criteria, and open decisions |
| `PROJECT_CONTEXT_FOR_CODEX.md` | Product scope and engineering constraints |
| `docs/DCSC_Project_Proposal_Fall26.pdf` | Submitted proposal and original source of truth |

If these files disagree, inspect the code and recent commits, then ask the team before changing a product rule. The implementation plan contains proposals as well as accepted choices; the phase results record observed outcomes.

## Current verified state

- Work on `feat/phase-4-deployment`, branched from the updated `master`. Phases 0–3 are implemented and verified locally, and PR #1 merged `feat/mvp-foundation` into `master` at `0d64630`. Check `git status -sb` and the branch log before editing.
- The local Docker Compose stack contains PostgreSQL, RabbitMQ, FastAPI, scheduler, worker, and the React app. FastAPI supports demo login, three listing categories, one-unit pending holds, confirmation, cancellation, waitlist joining, and personal reservation/waitlist/notification reads. PostgreSQL is authoritative for capacity. The scheduler expires holds, reconciles waiting users, and publishes outbox events. The worker promotes waitlisted users and persists notifications.
- Phase 3 UI: login, browse/filter, listing detail, category-aware posting, and personal activity views are implemented. Activity refreshes every ten seconds while open. TypeScript/Vite build, ten PostgreSQL/RabbitMQ tests, a fresh empty-database migration, a frontend-route API flow, and a Chromium browser interaction flow passed. Phase 4A local checks verified the production-built frontend and Caddy routing. See `docs/PHASE_RESULTS.md` for commands and limits.
- Local preview: `http://localhost:5173` (frontend and `/api/docs`), and `http://localhost:8000/health` (direct API). Copy `.env.example` to ignored `.env` and set local secrets before using the README's normal Compose commands.

## Agreed product and engineering choices

- Categories are `ITEM`, `SERVICE`, and `ACTIVITY` on one shared listing/reservation backend. Item offer modes are `SALE`, `SHARE`, and `DONATE`; price is informational and optional. A service time slot is a separate listing. Each reservation uses one unit.
- Holds are `PENDING` for a configurable default of 10 minutes, then may become `CONFIRMED`, `EXPIRED`, or `CANCELLED`. The API uses PostgreSQL row locks and transactions; Redis must never decide capacity. Existing waitlisted users have priority when capacity reopens.
- Seeded demo users use hashed passwords and a 12-hour signed bearer token. Owners cannot reserve their own listings. No real payments are planned.
- Test with real PostgreSQL and record measured results. Do not describe unverified cloud deployment, queue processing, or load capacity as complete.

## Next checkpoint: finish Phase 4 cloud verification

Phase 4A prepared the production static frontend, local-only Compose cloud overlay, and `deploy/README.md` for one `e2-small` GCE VM. Local build, Caddy routes, and merged Compose configuration passed; see `docs/PHASE_RESULTS.md`. The user chose access through an SSH tunnel, with no public web URL or domain. The GCP project and billing linkage were verified read-only; the user reported $48.75 credit through August 2027. The VM has **not** been created, so Phase 4 is incomplete. Next: push the Phase 4 branch after explicit approval, then create the VM only for an explicitly requested deployment/test session. Verify the full reservation and background-worker flow, restart persistence, and backup. Stop the VM immediately after testing and confirm its stopped state; do not leave it running between sessions. Record actual cloud results before calling Phase 4 complete.

Phase 5 is measured load testing and selected Redis listing-read cache and GCS listing images after the deployed core works. Decide which integrations are required for the course scope and what credentials/resources are available before changing code. Do not let cache or images affect PostgreSQL reservation correctness. The end-of-project documentation should reconcile these notes into the final technical record.

## Collaboration and update rules

- Get **explicit approval before each new file-change batch and commit**. An instruction that specifically authorizes committing each named substep covers those commits after verification; it is not approval for later phases. Use small, descriptive commits. Ask before every push unless the user has explicitly authorized pushing those exact changes. The user's current request authorizes the Phase 4 branch and preparation commit, but does not authorize pushing that branch or leaving a GCE VM running.
- After each phase, update this file's current state and next checkpoint. Append only verified versions, test commands/results, and limits to `docs/PHASE_RESULTS.md`. Update `README.md` when startup or test commands change. Update `IMPLEMENTATION_PLAN.md` only when the agreed approach changes.
- Before handing off, check `git status`, report uncommitted work, and identify what is running locally. A new agent should rerun the relevant checks in its own environment before relying on the recorded result.
