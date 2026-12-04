# CommunityHub

CommunityHub is the DCSC project by Hima Varshith Reddy Paduru and Deepika Palakonda. The repository is under phased implementation. The FastAPI API now supports demo login, listings, capacity-safe pending reservations, confirmation, cancellation, and waitlist joining. The React frontend is still a placeholder. RabbitMQ processing, periodic expiration, and in-app notifications are planned for the next phase.

## Local setup

Requirements: Docker Desktop with a running engine and Docker Compose. Copy `.env.example` to `.env`, then replace the example passwords and `APP_SECRET` with local values. The `.env` file is ignored by Git.

```powershell
Copy-Item .env.example .env
docker compose config --quiet
docker compose up --build -d
docker compose exec api alembic upgrade head
docker compose exec api python -m app.seed
docker compose ps
```

Open `http://localhost:5173` for the frontend, `http://localhost:8000/docs` for interactive API documentation, and `http://localhost:8000/health` for the API health check. RabbitMQ Management is at `http://localhost:15672` using the credentials from `.env`. PostgreSQL and RabbitMQ data use named Docker volumes; PostgreSQL is only exposed inside the Compose network.

The seed command can be rerun without duplicating its data. It creates six listings across items, services, and activities and three accounts: `alex@example.test`, `sam@example.test`, and `taylor@example.test`. Each uses the `DEMO_PASSWORD` value in `.env`. Use `POST /auth/login` to get a bearer token, then send it in the `Authorization` header for write and personal activity endpoints. The example `.env` values are for local development only.

## Phase 1 checks

```powershell
docker compose exec api pytest -q tests/test_reservations.py tests/test_concurrency.py
```

The tests use a separate `communityhub_test` database in the same PostgreSQL container. They cover listing validation, login and ownership, reservation state changes, waitlist priority, ten simultaneous requests for one unit, and confirmation racing lazy expiry. The API is authoritative for capacity; listing availability is an advisory display value.

To stop the stack without deleting its data:

```powershell
docker compose down
```

The planned data rules and later verification steps are in `IMPLEMENTATION_PLAN.md`. Verified checkpoint results are recorded in `docs/PHASE_RESULTS.md`.
