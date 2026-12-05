# CommunityHub: continue here

## Current state

- Phases 0–5 are implemented and verified. Phase 4 covers the private GCE deployment; Phase 5 adds Redis listing caching, private GCS images, frontend image upload/display, and local Locust measurements.
- The latest local integration suite passes 16 tests; the frontend build passes. Phase 5 GCS upload/read and cached availability were checked on GCE. See `docs/PHASE_RESULTS.md` only for exact measurements or limits.
- The `communityhub-demo` VM is **TERMINATED**. Its disk and the private GCS bucket remain. The ignored `backups/communityhub-demo-2026-12-04.sql` predates Phase 5; take a fresh backup before deleting the VM. Keep the VM running through an active test checkpoint, then stop it when work ends or for a long idle gap.
- Local Compose services were running at the last check. Use `README.md` for startup and tests.

## Final UI branch

- Work on `feat/final-feature-additions`, based on merged Phase 4 and Phase 5 `master`.
- The first UI batch is local commit `41c4a5f`: server-backed browse search/sorting/paging, listing titles in personal activity API responses, clearer hold/offer actions, photo preview/retry, and three credited illustrative hero photos. Fourteen integration tests and the frontend build passed locally; the local UI and image routes returned HTTP 200.
- Second UI batch: distinct post/confirm/cancel colors, keyboard focus, search clearing, and current/history activity. The local database was backed up to ignored `backups/communityhub-local-before-demo-reset.sql`, reset, and reseeded; load-test clutter is gone.
- Demo-content batch: the repeatable seed now provides six matching illustrative listing photos, two confirmed reservations, and Taylor waiting on Sam's full desk lamp. Bundled demo photos load without GCS; owner-uploaded photos still use private GCS and take precedence. Login accepts only existing accounts with the configured password. Review all final-branch commits before pushing.
- Final booking/details batch: optional public area, poster and price/time facts, confirmed versus temporary hold counts, clearer reservation states, and status-aware waitlist notifications. Migration `0004_location` adds the area; reseed to fill the six local examples. The app still uses demo login; real sign-up and a clean database are needed before any public or real-user launch.
- Preserve the reservation and waitlist rules. PostgreSQL remains authoritative for capacity; Redis is only a metadata cache.
- Before VM deletion, refresh the private off-VM PostgreSQL backup. The GCS bucket contains a live demo image.

## Work rules

- Read this file and `README.md` first. Open `IMPLEMENTATION_PLAN.md`, `PROJECT_CONTEXT_FOR_CODEX.md`, or the proposal only for a relevant product rule; open `docs/PHASE_RESULTS.md` only for exact verification evidence. Avoid re-reading full reports at every turn.
- Check the current branch and working tree before editing. Request approval for new file-change batches and commits unless the user's current instruction already authorizes them. Request approval before a push unless the user has authorized that push; the current request authorizes completing and merging Phase 4–5.
- Use small commits, report verification and remaining limits, and keep the handoff concise.
