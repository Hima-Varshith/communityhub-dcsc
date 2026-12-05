# CommunityHub implementation plan

**Status:** Phases 0–3 are locally verified and merged into `master` through PR #1. Phase 4 deployment and Phase 5 Redis/GCS integrations were verified on GCE; the VM is stopped. Phase 5 load measurements were recorded locally. Final UI and application polish, documentation, and branch review remain. This roadmap is based on `PROJECT_CONTEXT_FOR_CODEX.md`, the six-page `docs/DCSC_Project_Proposal_Fall26.pdf`, and an inspection of the repository. Phases are ordered by dependency and acceptance criteria for a two-person team.

## Finish line and scope

Deliver a runnable React/FastAPI application with the three listing categories, PostgreSQL-backed capacity-safe holds/confirmation/cancellation/waitlists, RabbitMQ-driven waitlist offers and persisted in-app notifications, periodic hold expiry, Docker Compose startup, seed data, focused tests, and a GCE deployment that runs the same containers. Integrate Redis listing-read cache and basic GCS images after the core path is stable. This meets the proposal's working-service aim and uses JSON, REST, PostgreSQL, RabbitMQ, and Docker/GCE as meaningful DCSC categories; Redis and GCS add two more when actually integrated. Listed prices are informational; there is no payment flow.

Keep one shared listing/reservation model. For the first version, each reservation or waitlist entry requests **one unit**. An item quantity, a service slot's number of places, and an activity's capacity all map to `listings.capacity`; a distinct service time slot is a distinct listing. This avoids a second availability model before the core invariant is proven. Owners cannot reserve their own listings. A user has at most one live hold/confirmed reservation or active waitlist entry per listing. Use a configurable 10-minute default hold and seeded demo accounts with signed login. These are the agreed starting choices; the proposal itself does not specify them.

## Component roles and user-facing contract

| Component | Role |
| --- | --- |
| React, TypeScript, Tailwind | Four views: browse listings, listing details, create listing, and my activity |
| FastAPI with JSON | Login and listing/reservation/waitlist/notification endpoints; validation and authorization |
| PostgreSQL | Authoritative users, listings, capacity, reservations, waitlist, outbox, and notifications |
| RabbitMQ and Python consumer | Deliver and process waitlist offers and notification events |
| Python scheduler | Expire holds, publish outbox events, and reconcile available capacity with waiting users |
| Docker Compose and GCE | Reproducible local stack and containerized cloud deployment |
| Redis and GCS | Later listing-read cache and optional listing-image storage |

Planned REST API (final request/response schema is set at checkpoint 0):

| Area | Endpoints |
| --- | --- |
| Identity | `POST /auth/login` |
| Listings | `GET /listings`, `GET /listings/{id}`, `POST /listings` |
| Reservations | `POST /listings/{id}/reservations`, `POST /reservations/{id}/confirm`, `POST /reservations/{id}/cancel` |
| Waitlist | `POST /listings/{id}/waitlist`, `GET /me/waitlist` |
| Personal activity | `GET /me/reservations`, `GET /me/notifications` |
| Operations | `GET /health` |

The seed command creates multiple demo users and curated examples in each listing category, including a capacity-one listing for contention and waitlist checks. Tests generate larger synthetic sets when needed; no external dataset is required. The UI shows server-provided availability as advisory, pending hold deadlines, waitlist status, and persisted notifications. Reservation transactions make the final availability decision.

**Checkpoint 0 API contract for review:** All IDs are integers; timestamps are UTC ISO 8601 strings. Successful endpoints return the resource or array directly. Errors use `{"detail":{"code":"...","message":"..."}}` with the HTTP statuses below. Authenticated requests use `Authorization: Bearer <token>`; the server derives the acting user from the token, never from a submitted user ID. Seeded accounts have hashed passwords; login accepts `{"email":"...","password":"..."}` and returns `access_token`, `token_type`, `expires_at`, and a minimal user record. Propose a 12-hour signed token for the demo, with logout clearing it in the browser.

- `POST /listings` accepts `category` (`ITEM`, `SERVICE`, `ACTIVITY`), `title`, `description`, positive integer `capacity`, and optional informational `price_cents`. `SERVICE` and `ACTIVITY` also require `starts_at` and `ends_at` with `starts_at < ends_at`; one service listing represents one time slot. The owner comes from the token. Reads include `id`, owner, these fields, and advisory `available_count`.
- `POST /listings/{id}/reservations` and `POST /listings/{id}/waitlist` need no request body because one request is always one unit. They return a reservation (`id`, `listing_id`, `status`, `expires_at`) or waitlist entry (`id`, `listing_id`, `status`, `position`), respectively. Confirmation and cancellation return the updated reservation; `GET /me/reservations`, `GET /me/waitlist`, and `GET /me/notifications` return arrays for the signed-in user.
- Use `201` for new listings, reservations, and waitlist entries; `200` for reads and successful state changes; `401` for absent/invalid login, `403` for another user's record, `404` for absent IDs, `409` for full capacity, duplicates, or invalid transitions, and `422` for malformed data. Keep the error `code` stable for the UI.

## Proposed correctness design to settle before coding

- **PostgreSQL is authoritative.** `listings` has `capacity > 0` and `allocated_count` constrained to `0..capacity`. `reservations` have `PENDING`, `CONFIRMED`, `EXPIRED`, or `CANCELLED`, plus `expires_at` for pending holds. `waitlist_entries` have `WAITING`, `OFFERED`, `FULFILLED`, or `CANCELLED`, ordered by `(created_at, id)`. The offer points to its pending reservation. Add unique constraints/indexes to prevent duplicate live reservations and waitlist entries per user/listing; use transactions for every transition.
- **One lock order:** lock the listing row before its reservations and waitlist rows. A transaction first expires overdue holds for that listing using database time, decrementing `allocated_count` once per successful state change. A new hold then locks the listing, checks both `allocated_count < capacity` and the absence of eligible waiting entries, increments the counter conditionally, and inserts `PENDING` with a configured deadline. A waiting user joins the waitlist when full; if capacity opens between the check and join, queue/reconciliation offers it. No direct request may jump ahead of an existing eligible waiter.
- **Confirm/cancel race:** confirmation locks the listing and reservation, rejects an overdue hold even if the periodic job has not run, and changes `PENDING -> CONFIRMED` without changing `allocated_count`. Cancelling `PENDING` or `CONFIRMED` changes state once and decrements the counter once; repeated calls return the current terminal state without a second release. Expiry only changes overdue `PENDING -> EXPIRED`. A released unit triggers promotion. Requests use database time, not browser time.
- **Waitlist offer:** the RabbitMQ consumer locks the listing, performs lazy expiry, selects the oldest eligible `WAITING` entry, and atomically changes it to `OFFERED` while creating a `PENDING` reservation and incrementing the counter. The offer's deadline is a normal hold deadline; user confirmation changes the entry to `FULFILLED`. If the offer expires or is cancelled, mark the entry terminal and offer the released unit to the next waiter. Repeated events or concurrent consumers must see the existing state and cannot make a second offer. An expired offer requires a new waitlist entry at the tail.
- **Queue consistency:** use a small PostgreSQL `outbox_events` table written in the same transaction as reservation changes. A scheduler publishes unpublished JSON events with stable IDs to a durable RabbitMQ queue, with publisher confirms, and marks them published; crash gaps can cause duplicate delivery. A consumer acknowledges only after its database transaction commits, retries transient failures, and uses event IDs/unique notification keys plus state checks for idempotency. The scheduler also periodically scans overdue holds and listings with waiting users plus free capacity, so missed or delayed promotion messages do not strand capacity. This is **at-least-once**, not exactly-once. The two implemented event types are `WAITLIST_CHECK` and `NOTIFICATION_REQUESTED`.
- **Cache and images:** Redis caches listing detail/browse metadata for a short TTL and is invalidated after commits; reservation decisions always read PostgreSQL. GCS stores optional listing images, with object name/URL metadata in PostgreSQL. A failed upload must not create a broken required image; local development can leave images empty. Never put GCS credentials in Git.

## Phases in dependency order

### 0. Fix the contract and scaffold

**Build:** Record the agreed choices above; create `backend/` (including `backend/tests/`), `frontend/`, `tests/` (Locust), `deploy/`, `compose.yaml`, `.env.example`, and `README.md`. Use one Python package for API, consumer, scheduler, Alembic migrations, and `app.seed`. Define JSON response/error shapes and environment variables (`DATABASE_URL`, RabbitMQ/Redis URLs, hold duration, GCS bucket/credential mode, demo auth secret). Use seeded demo accounts and signed login tokens so a client cannot impersonate another user by changing an arbitrary user ID header. Keep secrets local.

**Dependencies:** Team resolves the decisions below. **Verify:** `docker compose config` and a documented environment-variable checklist. **Accept:** both contributors can start from the same endpoint/schema/state contract; no feature relies on an unspecified identity or slot model. **Risk:** no existing code or installed stack is established; provisioning and package availability may consume time.

### 1. Persistence and reservation API

**Build:** FastAPI app, SQL migrations, PostgreSQL models/repository operations, signed demo login, and the repeatable seed command. Implement the identity, listing, reservation, waitlist, and personal reservation endpoints in the API table above. Define `201` for created resources, `409` for full/invalid state or duplicate active participation, `403` for another user's record, and `404` for absent resources. Return server-calculated hold deadlines and availability as advisory display values.

**Dependencies:** Phase 0. **Verify:** `docker compose up -d postgres api`, `docker compose exec api alembic upgrade head`, `docker compose exec api python -m app.seed`, then `docker compose exec api pytest -q tests/test_reservations.py tests/test_concurrency.py` (with `backend/` as the container workdir). Use real PostgreSQL, including a barriered test of simultaneous requests for a capacity-one listing and a test where confirmation races expiry. **Accept:** create/browse/reserve/confirm/cancel work; at no point does `allocated_count` exceed capacity or disagree with live rows after transactions settle; unauthorized changes fail. **Risk:** deadlocks or stale counters if lock order or rollback handling differs across paths. Do not proceed to UI polish while this gate fails.

### 2. Expiry, RabbitMQ, waitlist, and notifications

**Build:** `worker` consumer, `scheduler` for expiry/outbox publication/reconciliation, outbox table, notification table, `GET /me/notifications`, durable queue setup, retry/error logging. Use the same transition functions for API and scheduler. Queue payloads contain event ID, type, listing/reservation reference, and schema version; never trust message payload as capacity truth. Seed a short hold duration in test configuration.

**Dependencies:** Phase 1. **Verify:** `docker compose up -d postgres rabbitmq api worker scheduler`; run focused integration tests with actual RabbitMQ and PostgreSQL. Cancel/expire a full listing's hold, observe exactly one `OFFERED` entry and one pending reservation for the oldest waiter; publish the same event twice and restart the consumer with a pending message. Inspect `docker compose logs worker scheduler` and RabbitMQ Management UI when debugging. **Accept:** expiry occurs without a user request, waitlist offer reserves capacity, notification appears in `/me/notifications`, duplicates/crashes do not overallocate or duplicate persisted notifications. **Risk:** DB/queue publish gap, poison messages, worker crash; outbox and reconciliation address the gap, and failures need visible logs.

### 3. Reproducible local app and simple UI

**Build:** Dockerfiles and Compose services for frontend, API, worker, scheduler, PostgreSQL, RabbitMQ, and eventually Redis; volumes for persistent database/queue data; health checks, migration/seed instructions, safe defaults, `.env.example`. Build the four UI views in the component table: browse/filter categories, listing detail/reserve/join waitlist, create listing, and my activity with confirm/cancel/notifications. Show status and expiry timestamps clearly. Keep API calls and error display simple.

**Dependencies:** Phases 1–2 API contract. **Verify:** from a clean checkout, `docker compose up --build -d`, run documented migration/seed commands, `docker compose ps`, and complete the UI flow using two demo accounts. **Accept:** one person can follow README to reproduce the full listing -> hold -> confirmation/cancellation -> waitlist offer flow without editing source. **Risk:** startup races and broken browser-to-API URLs; health checks and a single documented base URL address them.

### 4. GCE deployment and operational check

**Build:** `deploy/` instructions/config for one small Compute Engine VM running the same Compose stack. Keep PostgreSQL and RabbitMQ in persistent Docker volumes on the VM disk. Bind the frontend and API to VM localhost, and reach the frontend through an SSH tunnel; a public web URL, domain, and TLS setup are outside this demo's scope. Provide environment/secrets setup, image build or pull steps, migration/seed/run/restart commands, and a basic backup note. GCS remains managed outside the VM. Avoid Kubernetes.

**Dependencies:** Phase 3 and available GCP project/quota/credentials. **Verify:** execute the deployment sequence on GCE, check `docker compose ps` and service logs, open the deployed UI through the SSH tunnel, and run one real reservation/expiry/waitlist scenario against the deployed API. Restart services and confirm persisted data survives. **Accept:** the cloud VM runs the core application and queue/worker path, not only a static UI. **Risk:** quotas, cost, SSH access, and host memory; validate early and document the actual topology and any unfinished cloud step without claiming deployment.

### 5. Redis, GCS, and measured tests

**Build:** Redis cache for selected listing reads with TTL/invalidation; optional GCS image upload/read path and local no-image fallback; `tests/locustfile.py`; concise README test commands and known limitations. Keep cache disabled or bypassed in correctness tests. Add only the tests needed to cover invalid transitions, stale holds, duplicate deliveries, FIFO promotion, and cross-user authorization.

**Dependencies:** stable phases 1–4; GCS bucket and credentials for image integration. **Verify:** `docker compose exec api pytest -q`; from the repository root, `locust -f tests/locustfile.py --headless -u 10 -r 2 -t 2m --host http://localhost:8000` and repeat at a second modest load level only if stable. Record actual latency/throughput and error rates, with seed size and hardware. Compare cached/uncached listing reads only when Redis path is working; upload/view an image in GCS and verify its object/metadata. **Accept:** tests pass, no overbooking under controlled concurrent load, and performance claims are based on recorded runs. **Risk:** stale cache or credential setup; never let either block PostgreSQL reservation correctness.

## Reduced-scope fallback

First finish **PostgreSQL + FastAPI/JSON + RabbitMQ worker + Docker Compose** with seeded data, simple UI, and one GCE VM; these provide at least four genuinely interacting categories (JSON encoding, REST API, relational database, message queue, and VM/containers). Keep single-unit listings, one default hold duration, one worker, and one scheduler. Prioritize a real PostgreSQL concurrency test and one complete waitlist/expiry demonstration. Cut Redis and GCS first if they are incomplete, stating that two of the seven proposed categories were not integrated. Cut Locust comparisons, fancy UI styling, and optional features next; keep a short smoke test and accurate README. If the outbox cannot be finished safely, publish after commit and rely on periodic database reconciliation for promotion, while clearly documenting that notifications can be lost on a publish failure. Do not describe this as reliable delivery. If GCE access is blocked, preserve a working Compose deployment and document the unfulfilled cloud commitment immediately.

## Team handoff and integration checkpoints

One contributor can own database schema, transition functions, worker/scheduler, and correctness tests. The other can own Compose, seed/setup, UI, and GCE deployment once the API contract is fixed. Integrate after phase 1 schema/API review, after phase 2 end-to-end queue test, and before cloud deployment. Both should run the same clean-start flow; avoid separate incompatible copies of models or state transitions.

At each checkpoint, review the proposed files and behavior before editing; then verify the acceptance criteria and review the diff before asking for commit approval. Preserve the test commands and observed results for the final software documentation. After the implementation is stable, update `README.md` with exact setup, configuration, deployment, and test commands, and add `docs/IMPLEMENTATION_NOTES.md` recording what was actually built, component communication, architectural decisions, test conditions/results, and known limits. This is software documentation; video and written-report work remain outside this plan.

## Decisions and assumptions for review

1. **Reservation edge rules:** one unit per reservation, one service slot per listing, and no owner self-reservation are agreed choices. An expired waitlist offer requires rejoining at the tail.
2. **Identity details:** seeded accounts with hashed passwords, email/password login, a 12-hour signed token, and browser-only logout are the agreed MVP design. Client-supplied user IDs alone would not protect ownership in normal demo flows.
3. **Hold and retry policy:** use a configurable 10-minute default hold, five-second expiry poll, and three worker processing attempts followed by a durable failed queue. Use short hold overrides only in tests.
4. **GCP readiness:** `dcsc-fall26-ucb` hosted the verified one-VM deployment on `communityhub-demo` in `us-central1-a`. SSH-tunneled access, the core API/worker flow, restart persistence, backup export, Redis, private GCS images, and twelve integration tests passed; the VM is stopped. The GCS bucket is `dcsc-fall26-ucb-communityhub-images` in `us-central1`, accessed with a dedicated VM service account and no key file. The user reported $48.75 promotional credit expiring August 2027, but the balance was not independently verified.
5. **Database/queue consistency:** Phase 2 uses a small transactional outbox. Retain the documented weaker delivery fallback only if later constraints force a deliberate scope reduction.
6. **Images and cache:** Redis listing metadata cache and private GCS listing images were integrated in Phase 5. PostgreSQL still supplies current availability and decides every reservation. A later UI checkpoint can refine image presentation and other user-facing details.

Optional product features stay separate: timed bidding, two-sided completion, AI listing assistance, location discovery, extra use cases, and coordination-strategy comparisons begin only after all finish-line gates pass. This plan covers software building and testing only.
