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

- Work on `feat/phase-5-integrations`, branched from the verified Phase 4 tip. Phases 0–3 were merged into `master` through PR #1 at `0d64630`; Phase 4 is pushed on `origin/feat/phase-4-deployment` and draft PR #2 awaits review/merge. Review and merge Phase 4 before targeting Phase 5 at `master`. Check `git status -sb` and the branch log before editing.
- The local Docker Compose stack contains PostgreSQL, RabbitMQ, FastAPI, scheduler, worker, and the React app. FastAPI supports demo login, three listing categories, one-unit pending holds, confirmation, cancellation, waitlist joining, and personal reservation/waitlist/notification reads. PostgreSQL is authoritative for capacity. The scheduler expires holds, reconciles waiting users, and publishes outbox events. The worker promotes waitlisted users and persists notifications.
- Phase 4 cloud checks verified the production build, SSH tunnel, reservation/waitlist/worker flow, restart persistence, and an off-VM PostgreSQL dump. Phase 5 added Redis listing metadata caching, private GCS listing images, frontend image display/upload, and measured local Locust workloads. Twelve PostgreSQL/RabbitMQ/Redis/image tests passed locally and on GCE; the actual GCS upload/read path and cached PostgreSQL capacity read passed on GCE. See `docs/PHASE_RESULTS.md` for conditions, numbers, and limits.
- The `communityhub-demo` GCE VM in `dcsc-fall26-ucb/us-central1-a` is **TERMINATED**. Its 20 GB boot disk persists. The private GCS bucket `dcsc-fall26-ucb-communityhub-images` persists and uses a dedicated bucket-scoped VM service account. Both disk and bucket can incur charges. The ignored `backups/communityhub-demo-2026-12-04.sql` predates Phase 5 image metadata; make a fresh backup before VM deletion. Local Docker Compose services were running at the last check.
- Local preview: `http://localhost:5173` (frontend and `/api/docs`), and `http://localhost:8000/health` (direct API). Copy `.env.example` to ignored `.env` and set local secrets before using the README's normal Compose commands.

## Agreed product and engineering choices

- Categories are `ITEM`, `SERVICE`, and `ACTIVITY` on one shared listing/reservation backend. Item offer modes are `SALE`, `SHARE`, and `DONATE`; price is informational and optional. A service time slot is a separate listing. Each reservation uses one unit.
- Holds are `PENDING` for a configurable default of 10 minutes, then may become `CONFIRMED`, `EXPIRED`, or `CANCELLED`. The API uses PostgreSQL row locks and transactions; Redis must never decide capacity. Existing waitlisted users have priority when capacity reopens.
- Seeded demo users use hashed passwords and a 12-hour signed bearer token. Owners cannot reserve their own listings. No real payments are planned.
- Test with real PostgreSQL and record measured results. Do not describe unverified cloud deployment, queue processing, or load capacity as complete.

## Next checkpoint: branch review and final UI/application pass

Phase 5 code and measurements are complete on the local branch. Review its diff and push only after explicit approval. Draft Phase 4 PR #2 needs review/merge, then Phase 5 can be reviewed against updated `master`. The user wants one final UI and application pass after Phases 4–5, including better use of images and any selected small features, before closing out. Confirm that final scope with the team, keep the reservation rules intact, and reconcile these checkpoint notes into final implementation documentation. `deploy/README.md` uses ordered `docker compose down` then `up -d --wait` for deliberate restarts because restarting the whole stack can race the one-shot migration against PostgreSQL.

## Collaboration and update rules

- Get **explicit approval before each new file-change batch and commit**. An instruction that specifically authorizes committing each named substep covers those commits after verification; it is not approval for later phases. Use small, descriptive commits. Ask before every push unless the user has explicitly authorized pushing those exact changes. Keep the GCE VM running through an active phase or major test checkpoint, then stop it when that work ends or for a long idle gap; do not stop and restart it between individual checks.
- After each phase, update this file's current state and next checkpoint. Append only verified versions, test commands/results, and limits to `docs/PHASE_RESULTS.md`. Update `README.md` when startup or test commands change. Update `IMPLEMENTATION_PLAN.md` only when the agreed approach changes.
- Before handing off, check `git status`, report uncommitted work, and identify what is running locally. A new agent should rerun the relevant checks in its own environment before relying on the recorded result.
