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

- Work on `feat/mvp-foundation`; `master` contains the original project documents. Check `git status` before editing. Phase 0 and Phase 1 are committed and pushed. The latest Phase 1 commit is `b9cf2c6`.
- The local Docker Compose stack contains PostgreSQL, RabbitMQ, FastAPI, and a React placeholder. FastAPI supports demo login, three listing categories, one-unit pending holds, confirmation, cancellation, waitlist joining, and personal reservation/waitlist reads. PostgreSQL is authoritative for capacity. RabbitMQ is running but has **no application worker yet**.
- Phase 1 verification: migration and seed completed; six example listings and three demo users were available; five PostgreSQL tests passed, including ten simultaneous requests for one unit and a confirmation/expiry race. See `docs/PHASE_RESULTS.md` for exact commands and versions. The frontend is still a placeholder.
- Local preview: `http://localhost:5173` (frontend), `http://localhost:8000/docs` (API), and `http://localhost:8000/health`. Copy `.env.example` to ignored `.env` and set local secrets before using the README's normal Compose commands.

## Agreed product and engineering choices

- Categories are `ITEM`, `SERVICE`, and `ACTIVITY` on one shared listing/reservation backend. Item offer modes are `SALE`, `SHARE`, and `DONATE`; price is informational and optional. A service time slot is a separate listing. Each reservation uses one unit.
- Holds are `PENDING` for a configurable default of 10 minutes, then may become `CONFIRMED`, `EXPIRED`, or `CANCELLED`. The API uses PostgreSQL row locks and transactions; Redis must never decide capacity. Existing waitlisted users have priority when capacity reopens.
- Seeded demo users use hashed passwords and a 12-hour signed bearer token. Owners cannot reserve their own listings. No real payments are planned.
- Test with real PostgreSQL and record measured results. Do not describe unverified cloud deployment, queue processing, or load capacity as complete.

## Next checkpoint: Phase 2 (approval pending)

Discuss and approve the Phase 2 design before editing application files. The intended result is periodic hold expiry without a user request, RabbitMQ-backed waitlist offers, persisted in-app notifications, and retry-safe processing. The plan proposes a small PostgreSQL outbox, one publisher/scheduler process, and one consumer process. See Phase 2 in `IMPLEMENTATION_PLAN.md` for acceptance criteria. Resolve the offer-expiry rule and retry settings during review.

After approval, implement one narrow checkpoint at a time: migration and event contract; expiry/outbox publisher; consumer/promotion/notifications; then integration tests and a clean Compose run. Preserve the listing-row-first lock order and verify duplicate messages cannot allocate or notify twice. Keep Phase 3 UI work separate.

## Collaboration and update rules

- The team requires **explicit approval before every file-change batch and before each commit**. Discuss each phase before implementation. Ask before pushing unless the team already authorized that push. Use small, descriptive commits; do not assume a phase is approved because it appears in the plan.
- After each phase, update this file's current state and next checkpoint. Append only verified versions, test commands/results, and limits to `docs/PHASE_RESULTS.md`. Update `README.md` when startup or test commands change. Update `IMPLEMENTATION_PLAN.md` only when the agreed approach changes.
- Before handing off, check `git status`, report uncommitted work, and identify what is running locally. A new agent should rerun the relevant checks in its own environment before relying on the recorded result.
