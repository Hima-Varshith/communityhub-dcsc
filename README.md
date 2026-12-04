# CommunityHub

CommunityHub is the DCSC project by Hima Varshith Reddy Paduru and Deepika Palakonda. The FastAPI API supports demo login, listings, capacity-safe pending reservations, confirmation, cancellation, and waitlist joining. A scheduler expires holds and publishes transactional outbox events to RabbitMQ; a worker creates waitlist offers and persisted in-app notifications. Redis caches listing metadata while PostgreSQL remains authoritative for capacity. Optional listing images use a private GCS bucket. The React frontend provides browse, listing details, posting, and personal activity views.

## Local setup

Requirements: Docker Desktop with a running engine and Docker Compose. Copy `.env.example` to `.env`, then replace the example passwords and `APP_SECRET` with local values. The `.env` file is ignored by Git.

```powershell
Copy-Item .env.example .env
docker compose config --quiet
docker compose up --build -d
docker compose exec api python -m app.seed
docker compose ps
```

Open `http://localhost:5173` for the production-built frontend served by Caddy. Its `/api` path forwards to FastAPI, so `http://localhost:5173/api/docs` and `http://localhost:5173/api/health` use the same browser origin. The API also remains available directly at `http://localhost:8000`. RabbitMQ Management is at `http://localhost:15672` using the credentials from `.env`. PostgreSQL and RabbitMQ data use named Docker volumes; PostgreSQL is only exposed inside the Compose network. Compose runs the one-shot `migrate` service before API, scheduler, and worker startup. It is safe to rerun; demo seeding remains an explicit command.

The seed command can be rerun without duplicating its data. It creates six listings across items, services, and activities and three accounts: `alex@example.test`, `sam@example.test`, and `taylor@example.test`. Each uses the `DEMO_PASSWORD` value in `.env`. Sign in through the frontend, or use `POST /auth/login` to get a bearer token for direct API calls. The frontend keeps the token in browser session storage and clears it on logout. The example `.env` values are for local development only.

An owner may add one optional JPEG, PNG, or WebP image of at most 5 MB to a listing. Set `GCS_BUCKET` and use Google Application Default Credentials to enable uploads; the GCE demo uses the private bucket and keyless service account described in `deploy/README.md`. With `GCS_BUCKET` blank, listing creation still works and image upload reports that storage is unavailable. Uploaded images are served through the API. Redis is an ephemeral cache with a 30-second metadata TTL; listing availability still comes from PostgreSQL. Set `CACHE_ENABLED=0` to disable it for a local comparison.

For a local walkthrough, sign in as Alex and post a capacity-one item. Sign in as Sam to reserve it, then as Taylor to join its waitlist. Cancel Sam's hold and open Taylor's **My activity** view; the offer and notification appear after background processing. Confirm Taylor's pending hold there. My activity refreshes every ten seconds while open and also has a manual Refresh button. Availability shown while browsing can change before an action succeeds.

## API and background checks

```powershell
docker compose exec api pytest -q
docker compose ps -a
docker compose logs --tail 30 worker scheduler
```

The tests use a separate `communityhub_test` database and isolated RabbitMQ queues. They cover listing validation, login and ownership, reservation state changes, waitlist priority, ten simultaneous requests for one unit, confirmation racing expiry, background expiry, FIFO promotion, expired-offer rejoining, duplicate and unacknowledged message delivery, notification persistence, failed-message routing, Redis cache behavior, and image authorization/validation. The API is authoritative for capacity; listing availability is an advisory display value. `GET /me/notifications` returns the signed-in user's 100 newest notifications. An expired waitlist offer is terminal; the user may join the waitlist again at the tail. Set `EXPIRY_POLL_SECONDS` and `MAX_EVENT_ATTEMPTS` in `.env` to tune the scheduler and worker.

For controlled local load checks, install `tests/requirements.txt`, set `DEMO_PASSWORD` to the value in your local `.env`, and run `locust -f tests/locustfile.py --headless -u 10 -r 2 -t 2m --host http://localhost:8000 CommunityUser`. Repeat with `-u 20` after checking the first result. This workload creates demo listings and reservations; use only demo data. `ListingReadUser` runs the read-only cache comparison. Measured results and limits are in `docs/PHASE_RESULTS.md`.

To stop the stack without deleting its data:

```powershell
docker compose down
```

The planned data rules and later verification steps are in `IMPLEMENTATION_PLAN.md`. The verified one-VM deployment and restart procedure is in `deploy/README.md`; the demo VM is stopped between test sessions. Verified checkpoint results are recorded in `docs/PHASE_RESULTS.md`.
