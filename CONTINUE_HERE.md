# CommunityHub: continue here

## Current state

- Phases 0–5 are implemented and verified. Phase 4 covers the private GCE deployment; Phase 5 adds Redis listing caching, private GCS images, frontend image upload/display, and local Locust measurements.
- Twelve integration tests passed locally and on GCE. The GCS upload/read flow and cached listing availability were checked on GCE. See `docs/PHASE_RESULTS.md` only when exact measurements or test limits are needed.
- The `communityhub-demo` VM is **TERMINATED**. Its disk and the private GCS bucket remain. The ignored `backups/communityhub-demo-2026-12-04.sql` predates Phase 5; take a fresh backup before deleting the VM. Keep the VM running through an active test checkpoint, then stop it when work ends or for a long idle gap.
- Local Compose services were running at the last check. Use `README.md` for startup and tests.

## Next checkpoint: final feature branch

- Start from updated `master` after the Phase 4 and Phase 5 PRs merge. Use a separate feature branch for final UI and application additions.
- Decide on image presentation and any small user-facing features with the team. Current images are owner uploads. The app still uses demo login; real sign-up and a clean database are needed before any public or real-user launch. Keep demo accounts and load-test listings out of that deployment.
- Preserve the reservation and waitlist rules. PostgreSQL remains authoritative for capacity; Redis is only a metadata cache.
- Before VM deletion, refresh the private off-VM PostgreSQL backup. The GCS bucket contains a live demo image.

## Work rules

- Read this file and `README.md` first. Open `IMPLEMENTATION_PLAN.md`, `PROJECT_CONTEXT_FOR_CODEX.md`, or the proposal only for a relevant product rule; open `docs/PHASE_RESULTS.md` only for exact verification evidence. Avoid re-reading full reports at every turn.
- Check the current branch and working tree before editing. Request approval for new file-change batches and commits unless the user's current instruction already authorizes them. Request approval before a push unless the user has authorized that push; the current request authorizes completing and merging Phase 4–5.
- Use small commits, report verification and remaining limits, and keep the handoff concise.
