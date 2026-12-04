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
