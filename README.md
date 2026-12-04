# CommunityHub

CommunityHub is the DCSC project by Hima Varshith Reddy Paduru and Deepika Palakonda. The repository is under phased implementation. The current scaffold provides a FastAPI health endpoint, a React placeholder, PostgreSQL, and RabbitMQ through Docker Compose. Reservation features are not implemented yet.

## Local setup

Requirements: Docker Desktop with a running engine and Docker Compose. Copy `.env.example` to `.env`, then replace the example passwords and `APP_SECRET` with local values. The `.env` file is ignored by Git.

```powershell
Copy-Item .env.example .env
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

Open `http://localhost:5173` for the frontend and `http://localhost:8000/health` for the API. RabbitMQ Management is at `http://localhost:15672` using the credentials from `.env`. PostgreSQL and RabbitMQ data use named Docker volumes.

To stop the stack without deleting its data:

```powershell
docker compose down
```

The planned API, data rules, and later verification steps are in `IMPLEMENTATION_PLAN.md`. Actual checkpoint results will be recorded in `docs/PHASE_RESULTS.md`.
