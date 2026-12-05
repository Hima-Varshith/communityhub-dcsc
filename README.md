# CommunityHub

## Project overview

- **Purpose:** A community marketplace for sharing or selling items, offering services, and organizing activities.
- **Team members:** Hima Varshith Reddy Paduru and Deepika Palakonda.
- **Scope:** The code is public for the course submission; the running demo uses seeded accounts and local or SSH tunnel access. Public registration and production hosting are outside the project scope.

## Features

- Browse listings by category, keyword, and sort order; view the poster, area, price or time, photo, and current availability.
- Post items, services, or activities with an optional area; add one image when GCS uploads are configured.
- Place a temporary hold, confirm or cancel a reservation, and join a FIFO waitlist when a listing is full.
- Receive in-app waitlist offers and reservation notifications; review active holds, deadlines, and history in My activity.

## System architecture

- **Interface:** React and TypeScript, served by Caddy with `/api` requests forwarded to FastAPI.
- **Application:** FastAPI handles authentication, listings, reservations, image access, and personal activity.
- **State:** PostgreSQL is authoritative for capacity and reservation transitions; Redis caches listing metadata but never decides availability.
- **Background work:** A scheduler publishes transactional outbox events to RabbitMQ; a worker processes waitlist offers and notifications.
- **Images:** Bundled photos illustrate seeded local listings. When configured, owner uploads are stored in a private GCS bucket and served through the API.

## Run the service locally

- **Prerequisite:** Install Docker Desktop or Docker Engine with the Compose plugin.
- **Configure:** From the repository root, copy `.env.example` to `.env` (`Copy-Item .env.example .env` in PowerShell or `cp .env.example .env` in Bash). Replace the example values for `POSTGRES_PASSWORD`, `RABBITMQ_PASSWORD`, `APP_SECRET`, and `DEMO_PASSWORD`; keep `.env` out of Git. Leave `GCS_BUCKET` empty for local use.
- **Start:** Run `docker compose up --build -d --wait` from the repository root. Compose runs the database migration and starts the API, worker, scheduler, and web interface.
- **Add demo data:** Run `docker compose exec api python -m app.seed`. This creates four demo accounts, six illustrated listings, two confirmed reservations, and one waitlist example. Sign in at `http://localhost:5173` with `alex@example.test`, `sam@example.test`, `taylor@example.test`, or `hima@example.test` and the `DEMO_PASSWORD` value from `.env`.
- **Check and stop:** Open `http://localhost:5173/api/health` for the health check or `/api/docs` for API documentation. Run `docker compose down` to stop the service while retaining its database volumes.

## Testing

- Run the backend integration suite with `docker compose exec api pytest -q`; from `frontend/`, run `npm ci` and then `npm run build` for the UI build. The final local backend suite passed 16 integration tests, and the frontend build passed.
- A local 20-user mixed Locust run completed 1,685 requests with zero failures and 120 ms aggregate p95 latency. This is a local measurement, not a GCE capacity claim; see [phase results](docs/PHASE_RESULTS.md) for the workload and limitations.

## GCE demo deployment

- Provision an Ubuntu VM with Docker, transfer the reviewed source, create a private `.env`, and start the stack with `sudo docker compose --env-file .env -f compose.yaml -f compose.cloud.yaml up --build -d`. Access the web interface through an SSH tunnel; the VM does not expose a public web endpoint.
- Follow the [deployment guide](deploy/README.md) for exact VM setup, tunnel, optional private GCS image storage, backup, and shutdown commands. The GCS upload path was verified on the VM during Phase 5; the final UI changes were verified locally.

## Project records

- [Final project report](docs/DCSC_Project_Report_Fall26.pdf): project goals, system architecture, implementation, evaluation, and limitations.
- [Original proposal](docs/DCSC_Project_Proposal_Fall26.pdf) and [implementation plan](IMPLEMENTATION_PLAN.md): goals, design, and reservation rules.
- [Phase results](docs/PHASE_RESULTS.md): test methods, load measurements, fixes, and limitations.
- [Image credits](docs/IMAGE_CREDITS.md): sources for bundled illustrative photos.
