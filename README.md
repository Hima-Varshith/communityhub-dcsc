# CommunityHub

## Project overview

- **Purpose:** A community marketplace for sharing or selling items, offering services, and organizing activities.
- **Team:** Hima Varshith Reddy Paduru and Deepika Palakonda; developed for DCSC.
- **Scope:** A private course demo with seeded accounts and examples. Public registration and production hosting are outside the current scope.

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

## Local demo and verification

- **Requirements:** Docker Desktop with Docker Compose. Copy `.env.example` to `.env` and replace the example secrets.
- **Start:** Run `docker compose up --build -d --wait`; open `http://localhost:5173` (`/api/docs` for API documentation).
- **Demo data:** Run `docker compose exec api python -m app.seed` to add four demo accounts, six illustrated listings, two confirmed reservations, and one waitlist example. The accounts use `DEMO_PASSWORD` from `.env`; no sign-up flow is provided.
- **Checks:** Run `docker compose exec api pytest -q` and `npm run build` from `frontend/`. The final local backend suite passed 16 integration tests and the frontend build passed.
- **Measured workload:** A local 20-user mixed Locust run completed 1,685 requests with zero failures and 120 ms aggregate p95 latency. This is a local measurement, not a GCE capacity claim.

## Deployment and project records

- **GCE demo:** A single private Ubuntu VM runs the Compose stack; access is through an SSH tunnel. The GCS upload path was verified there during Phase 5. The final UI changes were verified locally.
- [Final project report](docs/DCSC_Project_Report_Fall26.pdf): project goals, system architecture, implementation, evaluation, and limitations.
- [Original proposal](docs/DCSC_Project_Proposal_Fall26.pdf) and [implementation plan](IMPLEMENTATION_PLAN.md): goals, design, and reservation rules.
- [Phase results](docs/PHASE_RESULTS.md): test methods, load measurements, fixes, and limitations.
- [Deployment guide](deploy/README.md): VM, GCS, backup, and shutdown procedures.
- [Image credits](docs/IMAGE_CREDITS.md): sources for bundled illustrative photos.
