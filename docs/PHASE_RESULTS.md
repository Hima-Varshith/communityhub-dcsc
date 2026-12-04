# Phase results

Short checkpoint record. Update each phase with verified commands, versions, and blockers; reconcile useful details into the final README and implementation notes later.

## Phase 0 — foundation (verified)

- **Built:** FastAPI `/health` scaffold, React/Tailwind scaffold, PostgreSQL/RabbitMQ Compose services, environment example, Git ignore rules, local setup README, and a proposed API contract in `IMPLEMENTATION_PLAN.md`. No reservation logic yet.
- **Versions:** local Node 22.14.0, npm 10.9.2, Docker/Compose 29.9.2/5.6.1. Containers: Python 3.12.16, FastAPI 0.115.12, Uvicorn 0.34.2, PostgreSQL 16.16, RabbitMQ 4.4.1, Node 22.23.5, npm 10.9.9. Frontend lockfile: React/React DOM 19.0.0, Vite 6.4.6, TypeScript 5.8.3, Tailwind CSS 4.3.5; other versions are in `frontend/package-lock.json`.
- **Passed:** `npm.cmd run build`; `npm.cmd audit --audit-level=high` (0 vulnerabilities); `docker compose --env-file .env.example config --quiet`; `docker compose --env-file .env.example up --build -d`; `docker compose --env-file .env.example ps` (PostgreSQL, RabbitMQ, API healthy; frontend running); `GET http://localhost:8000/health` (`{"status":"ok"}`); `GET http://localhost:5173` (HTTP 200, expected page title); `git diff --check`.
- **Fix during verification:** PostgreSQL host port 5432 was already occupied. Removed its unnecessary host port mapping; API still reaches it through the Compose network. Updated Vite and Tailwind build packages after npm reported two development-dependency advisories; the final audit reports zero.
- **Scope limit:** this verifies the scaffold and service startup only. The login/request shapes were reviewed before Phase 1. Database-backed API actions, queue processing, and reservation tests belong to later phases.

## Phase 1 — reservation API (verified locally)

- **Built:** PostgreSQL migration for users, three listing categories, reservations and FIFO waitlist entries; seeded demo users/listings; signed demo login; listing, reservation, confirmation, cancellation, waitlist-join, and personal activity endpoints. RabbitMQ processing and periodic expiry are Phase 2.
- **Versions added:** Alembic 1.17.2, psycopg 3.2.10, PyJWT 2.10.1, SQLAlchemy 2.0.44, Pytest 8.4.2, and HTTPX 0.28.1, pinned in `backend/requirements.txt`.
- **Passed:** `docker compose --env-file .env.example up --build -d api`; `docker compose --env-file .env.example exec -T api alembic upgrade head`; `docker compose --env-file .env.example exec -T api python -m app.seed` twice (still three users and six listings); `docker compose --env-file .env.example exec -T api pytest -q tests/test_reservations.py tests/test_concurrency.py` (5 passed, including ten concurrent attempts for one unit, a confirmation/expiry race, and rejection of a token without an expiry claim). Live HTTP checks covered login, all three listing categories, a pending hold, cancellation, API health, and frontend HTTP 200. The test suite uses a separate `communityhub_test` database.
- **Limits:** `GET /health` checks API process health; it is not a database readiness probe. The frontend remains a placeholder. Periodic expiry, waitlist offers, RabbitMQ processing, and notifications are Phase 2. Pytest emits one dependency deprecation warning from Starlette.

## Phase 2 — background processing (verified locally)

- **Built:** `0002_async` migration for transactional outbox and persisted notifications; scheduler for periodic expiry, free-capacity reconciliation, and confirmed RabbitMQ publication; worker for FIFO waitlist offers, notification persistence, retries, and durable failed queue; `GET /me/notifications`; Compose scheduler/worker services.
- **Version added:** Pika 1.3.2, pinned in `backend/requirements.txt`. Defaults: five-second scheduler poll, three processing attempts, ten-minute holds. Expired offers require a new waitlist entry at the tail.
- **Passed:** `docker compose --env-file .env.example up --build -d api scheduler worker`; `docker compose --env-file .env.example exec -T api alembic upgrade head`; `docker compose --env-file .env.example exec -T api pytest -q` (8 passed). Tests use real PostgreSQL plus isolated durable RabbitMQ queues, and cover background expiry without an API request, FIFO offer, duplicate delivery without extra allocation/notifications, confirmation notification, and failed-message routing after three attempts. `docker compose --env-file .env.example ps` showed API healthy and scheduler/worker running. A live HTTP smoke check created a listing with Alex, reserved with Sam, waitlisted Taylor, cancelled Sam's hold, and observed Taylor's offer plus notification within 15 seconds. `git diff --check` passed.
- **Limits:** the automated tests call scheduler/consumer functions against real services but do not restart a consumer with an unacknowledged message. The live smoke check covered cancellation and offer, while expiry without a request is covered by integration test. The React frontend remains a placeholder. Starlette emits one dependency deprecation warning.

## Phase 3A — startup and browser API route (verified locally)

- **Built:** one-shot Compose `migrate` service that must finish successfully before API, scheduler, and worker start; Vite `/api` proxy to FastAPI, with the prefix removed upstream. No package versions changed.
- **Passed:** `docker compose --env-file .env.example config --quiet`; `npm.cmd run build`; `docker compose --env-file .env.example up --build -d`; then `docker compose --env-file .env.example down` and `docker compose --env-file .env.example up -d` with existing volumes preserved. `docker compose --env-file .env.example ps -a` showed `migrate` exited 0, API healthy, and frontend/scheduler/worker running. Frontend-origin `GET /api/health` and `POST /api/auth/login` succeeded. `docker compose --env-file .env.example exec -T api pytest -q` passed 8 tests.
- **Limits:** this verifies startup ordering with an existing database and volumes, not a fresh empty database. Vite currently serves the frontend in development mode; production static serving belongs to the deployment checkpoint. The UI is still a placeholder. Starlette emits the same dependency deprecation warning.

## Phase 3B — local UI views (build verified)

- **Built:** React login/logout with session storage; category-filtered browse and detail views; item/service/activity listing form; reservation, waitlist, and notification activity view; shared `/api` client and server error display. No new packages.
- **Passed:** `npm.cmd run build` (TypeScript and Vite production build).
- **Limits:** browser interaction and responsive visual checks are pending Phase 3C. Activity refresh is manual at this checkpoint; server-side reservation correctness remains authoritative.

## Phase 3C — live state and local flow (verified locally)

- **Built:** ten-second activity refresh while the view is open, without replacing loaded cards during each refresh; focused PostgreSQL/RabbitMQ tests for FIFO promotion, expired-offer rejoining at the tail, and redelivery after a committed offer but before message acknowledgment. Long listing titles wrap on narrow screens.
- **Passed:** `npm.cmd run build`; `docker compose --env-file .env.example exec -T api pytest -q` (10 passed); fresh temporary PostgreSQL database migrated by the Compose `migrate` service to `0002_async`, then removed. A local flow through `http://localhost:5173/api` covered listing creation, hold, waitlist join, cancellation, offer, confirmation, and both notifications. An interactive Chromium check clicked through the same flow using Alex, Sam, and Taylor, found no browser page errors, and confirmed no horizontal overflow at 390 px. Desktop and mobile screenshots were visually inspected. The browser check used temporary Chromium 158.0.8127.36 and Playwright Core 1.57.0 inside the running frontend container; neither is a project dependency.
- **Limits:** the frontend container serves Vite in development mode and needs production static serving for Phase 4. The browser check was a local smoke test, not a committed UI regression suite. Starlette still emits one dependency deprecation warning.

## Phase 4A — private VM deployment preparation (verified locally)

- **Built:** production frontend image using Node 22 for the Vite build and Caddy 2.11.9 for static files and `/api` forwarding; a Compose cloud overlay that restarts services without publishing a public web port; a one-VM GCE runbook using an SSH tunnel. The local frontend remains at `127.0.0.1:5173`.
- **GCP read-only checks:** account `hipa5096@colorado.edu` authenticated; project `dcsc-fall26-ucb` active with billing linked and Compute API enabled. No VM exists. `e2-small` is available in `us-central1-a` and regional E2 CPU quota is unused. The user reported $48.75 promotional credit expiring August 2027; that balance was not available through the CLI check.
- **Passed:** Docker Engine 29.9.2 / Compose 5.6.1; `docker compose --env-file .env.example -f compose.yaml -f compose.cloud.yaml config --quiet`; `docker compose --env-file .env.example up --build -d frontend` (TypeScript and Vite build); Caddy configuration validation; HTTP 200 for `/`, `/api/health`, `/api/docs`, `/openapi.json`, SPA fallback `/my-activity`, and `POST /api/auth/login` through the frontend. Merged cloud Compose binds frontend, API, and RabbitMQ host ports only to `127.0.0.1`. `git diff --check` passed.
- **Limits:** the VM, SSH tunnel, cloud startup, reservation flow, persistence after restart, and backup have not yet been tested. No cloud resource was created. The `e2-small` memory fit during a VM build remains unverified.
