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

- Work on `feat/mvp-foundation`; `master` contains the original project documents. Check `git status` before editing. Phases 0, 1, 2, and Phase 3A are implemented and verified locally. Check the branch log and remote before assuming a checkpoint is pushed.
- The local Docker Compose stack contains PostgreSQL, RabbitMQ, FastAPI, scheduler, worker, and a React placeholder. FastAPI supports demo login, three listing categories, one-unit pending holds, confirmation, cancellation, waitlist joining, and personal reservation/waitlist/notification reads. PostgreSQL is authoritative for capacity. The scheduler expires holds, reconciles waiting users, and publishes outbox events. The worker promotes waitlisted users and persists notifications.
- Phase 3A verification: Compose migration completed before API/worker/scheduler startup after a stop/start with persistent volumes; frontend `/api` proxy handled GET health and POST login; the backend suite passed eight tests. See `docs/PHASE_RESULTS.md` for commands and limits. The frontend is still a placeholder.
- Local preview: `http://localhost:5173` (frontend and `/api/docs`), and `http://localhost:8000/health` (direct API). Copy `.env.example` to ignored `.env` and set local secrets before using the README's normal Compose commands.

## Agreed product and engineering choices

- Categories are `ITEM`, `SERVICE`, and `ACTIVITY` on one shared listing/reservation backend. Item offer modes are `SALE`, `SHARE`, and `DONATE`; price is informational and optional. A service time slot is a separate listing. Each reservation uses one unit.
- Holds are `PENDING` for a configurable default of 10 minutes, then may become `CONFIRMED`, `EXPIRED`, or `CANCELLED`. The API uses PostgreSQL row locks and transactions; Redis must never decide capacity. Existing waitlisted users have priority when capacity reopens.
- Seeded demo users use hashed passwords and a 12-hour signed bearer token. Owners cannot reserve their own listings. No real payments are planned.
- Test with real PostgreSQL and record measured results. Do not describe unverified cloud deployment, queue processing, or load capacity as complete.

## Next checkpoint: Phase 3B UI

The Phase 2 rules are: expired offers are terminal and require rejoining at the tail; scheduler poll defaults to five seconds; worker retries up to three processing attempts, then routes the raw message to a durable failed queue. Outbox events are `WAITLIST_CHECK` and `NOTIFICATION_REQUESTED`.

Implement the agreed UI views: login, browse and category filter, listing detail with reserve/waitlist actions, create listing, and my activity with reservation/waitlist/notification status. Use `/api` for browser requests and show server-side conflict messages. Ask for explicit approval before file changes and commits. The end-of-project documentation should reconcile these phase notes into the final technical record.

## Collaboration and update rules

- The team requires **explicit approval before every file-change batch and before each commit**. Discuss each phase before implementation. Ask before pushing unless the team already authorized that push. Use small, descriptive commits; do not assume a phase is approved because it appears in the plan.
- After each phase, update this file's current state and next checkpoint. Append only verified versions, test commands/results, and limits to `docs/PHASE_RESULTS.md`. Update `README.md` when startup or test commands change. Update `IMPLEMENTATION_PLAN.md` only when the agreed approach changes.
- Before handing off, check `git status`, report uncommitted work, and identify what is running locally. A new agent should rerun the relevant checks in its own environment before relying on the recorded result.
