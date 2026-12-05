# CommunityHub: continue here

## Current state

- Phases 0–5 are implemented and verified. Phase 4 covers the private GCE deployment; Phase 5 adds Redis listing caching, private GCS images, frontend image upload/display, and local Locust measurements.
- Twelve integration tests passed locally and on GCE. The GCS upload/read flow and cached listing availability were checked on GCE. See `docs/PHASE_RESULTS.md` only when exact measurements or test limits are needed.
- The `communityhub-demo` VM is **TERMINATED**. Its disk and the private GCS bucket remain. The ignored `backups/communityhub-demo-2026-12-04.sql` predates Phase 5; take a fresh backup before deleting the VM. Keep the VM running through an active test checkpoint, then stop it when work ends or for a long idle gap.
- Local Compose services were running at the last check. Use `README.md` for startup and tests.

## Final UI branch

- Work on `feat/final-feature-additions`, based on merged Phase 4 and Phase 5 `master`.
- The first UI batch is local commit `41c4a5f`: server-backed browse search/sorting/paging, listing titles in personal activity API responses, clearer hold/offer actions, photo preview/retry, and three credited illustrative hero photos. Fourteen integration tests and the frontend build passed locally; the local UI and image routes returned HTTP 200.
- Second UI review: the layout is sound, but action colors were too similar, search lacked a clear control, and old activity could obscure active holds. The second batch adds an accent for posting, a distinct confirmation color, a cancel treatment, keyboard focus styles, search clearing, a current/history switch, and narrow-screen layout fixes. The frontend build and local route checks passed. The local database was backed up to ignored `backups/communityhub-local-before-demo-reset.sql`, reset, and reseeded with six baseline listings; the load-test clutter is gone locally. Review both UI commits before pushing.
- Demo-content batch: the repeatable seed now provides six matching illustrative listing photos, two confirmed reservations, and Taylor waiting on Sam's full desk lamp. Bundled demo photos load without GCS; owner-uploaded photos still use private GCS and take precedence. Login accepts only existing accounts with the configured password. Fifteen integration tests and the frontend build passed locally; all six image routes returned HTTP 200 and a random login was rejected. Review all final-branch commits before pushing.
- Current listing photos are owner uploads; the hero photos are illustrations, not listing photos. The app still uses demo login; real sign-up and a clean database are needed before any public or real-user launch. Keep demo accounts and load-test listings out of that deployment.
- Preserve the reservation and waitlist rules. PostgreSQL remains authoritative for capacity; Redis is only a metadata cache.
- Before VM deletion, refresh the private off-VM PostgreSQL backup. The GCS bucket contains a live demo image.

## Work rules

- Read this file and `README.md` first. Open `IMPLEMENTATION_PLAN.md`, `PROJECT_CONTEXT_FOR_CODEX.md`, or the proposal only for a relevant product rule; open `docs/PHASE_RESULTS.md` only for exact verification evidence. Avoid re-reading full reports at every turn.
- Check the current branch and working tree before editing. Request approval for new file-change batches and commits unless the user's current instruction already authorizes them. Request approval before a push unless the user has authorized that push; the current request authorizes completing and merging Phase 4–5.
- Use small commits, report verification and remaining limits, and keep the handoff concise.
