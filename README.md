# CommunityHub

A community marketplace for items, services, and activities, built by Hima Varshith Reddy Paduru and Deepika Palakonda for DCSC.

## What works

- Browse listings with category filters, search, sorting, and paging; owners can post with an optional area and one JPEG, PNG, or WebP photo (up to 5 MB).
- Reserve one unit, confirm or cancel a pending hold, and join a waitlist when a listing is full.
- Receive waitlist offers and in-app notifications through the scheduler and RabbitMQ worker.
- Browse listing metadata through Redis; PostgreSQL supplies current availability and decides reservations.
- Use listing details to see the poster, area, asking price or time, confirmed bookings, temporary holds, and the next reservation step. My activity shows hold deadlines and keeps waitlist-offer notifications aligned with reservation status.

## Run locally

- Requirements: Docker Desktop with Docker Compose.
- Copy `.env.example` to ignored `.env` and replace the example passwords and `APP_SECRET`.
- Start the stack:

```powershell
Copy-Item .env.example .env
docker compose config --quiet
docker compose up --build -d --wait
docker compose ps -a
```

- Open the UI at `http://localhost:5173`; API docs are at `http://localhost:5173/api/docs`.
- For a **local demo only**, run `docker compose exec api python -m app.seed`. It adds four demo accounts (`alex@example.test`, `sam@example.test`, `taylor@example.test`, `hima@example.test`), six listings with illustrative photos, two confirmed reservations, and a waitlist example. Only those accounts can sign in; there is no sign-up flow. All use `DEMO_PASSWORD` from `.env`. Do not seed a public or real-user deployment.
- Set `GCS_BUCKET` and Google Application Default Credentials to enable image uploads. With `GCS_BUCKET` blank, listing creation works and image uploads return a configuration error. The GCE demo uses the private bucket in [deployment instructions](deploy/README.md).
- Demo walkthrough: sign in as Sam and cancel the confirmed **Desk lamp** reservation; sign in as Taylor to see the waitlist offer and confirm the new hold. Alex has a separate confirmed **Badminton** reservation. The six bundled photos illustrate these demo listings; owner-uploaded photos still use private GCS when configured.
- Stop without deleting database volumes: `docker compose down`.

## Check the app

- Run integration tests: `docker compose exec api pytest -q`. They use a separate test database and isolated RabbitMQ queues.
- Check services and worker logs: `docker compose ps -a` and `docker compose logs --tail 30 worker scheduler`.
- Run the demo-only Locust workload with `tests/requirements.txt`; commands and measured results are in [phase results](docs/PHASE_RESULTS.md).

## Project notes

- [Deployment](deploy/README.md): private GCE demo, GCS setup, backup, and shutdown.
- [Implementation plan](IMPLEMENTATION_PLAN.md): architecture, rules, and acceptance criteria.
- [Phase results](docs/PHASE_RESULTS.md): verified test results and limits.
- [Image credits](docs/IMAGE_CREDITS.md): sources for the illustrative browse-page photos.
- [Continue here](CONTINUE_HERE.md): current handoff and next checkpoint.
