# CommunityHub — DCSC Fall 2026 Implementation Context

> **Purpose:** Give Codex the full project context and ask it to create an implementation plan **only**. Do not start coding until the team reviews and approves that plan.
>
> **Source of truth:** The team's submitted document, `DCSC_Project_Proposal_Fall26.pdf`. This file translates its commitments into actionable engineering context. Where details are not finalized, mark them as decisions to resolve; do not present guesses as established requirements.

## 1. Project identity and constraints

- **Academic title:** Scalable Unified Marketplace and Community Services Platform
- **Working product name:** CommunityHub
- **Suggested repository:** `communityhub-dcsc`
- **Participants:** Hima Varshith Reddy Paduru and Deepika Palakonda
- **Course:** Data Center Scale Computing (DCSC), Fall 2026
- **Delivery priority:** Build an actually running, reproducible system before adding speculative features.
- **Team size:** Two. Do not propose a large production platform.
- **Goal for this Codex session:** Audit the current repository (if any) and generate a realistic step-by-step implementation plan. **Planning only; no implementation yet.**

## 2. What we are building

A unified, cloud-hosted community platform. People can be both providers and recipients. They can create and browse listings for:

1. **Items/resources:** books, furniture, electronics, surplus food; items may be offered for sale, sharing, or donation.
2. **Services/help:** tutoring, moving help, or similar services modeled as limited bookable slots.
3. **Activities/groups:** badminton, study groups, and other capacity-limited participation.

**Key simplification:** These are different *listing categories*, not three independent products. A shared listing/reservation backend handles limited availability, temporary holds, confirmations, cancellations, and waitlists. Listed prices may be informational; **no real payment processing**.

**Main DCSC question:** How can the system coordinate concurrent reservations consistently while processing related events asynchronously, using real cloud/data-center software components?

## 3. Committed MVP — implement these first

- **Listings:** create, browse, and view a listing in each of the three categories, with appropriate capacity/quantity and basic details. Keep user identity/account handling simple enough to support ownership and reservation actions.
- **Reservations:** reserve available capacity without overbooking, even when requests arrive concurrently.
- **Temporary holds:** newly reserved capacity is in a `PENDING` state until explicitly confirmed or until its deadline passes. Use one configurable default hold duration initially (for example 10 minutes); the exact value is a decision, not a hard requirement.
- **Confirmation/cancellation:** user confirms a pending reservation or cancels an eligible reservation; capacity changes consistently.
- **Waitlists:** user can join when availability is exhausted. Released capacity can be offered to the next eligible waitlisted user, using an explicit state transition and an expiration/confirmation opportunity.
- **Expiration:** a periodic process expires overdue pending holds and releases capacity without requiring a user request.
- **In-app notifications:** minimal persisted notifications (e.g., reservation confirmed, cancelled, or waitlist spot offered), shown when users check the UI. No SMS, email, mobile push, or WebSockets required.
- **Basic web UI:** listing exploration, create listing, listing details/reserve, and my activity/status. A clean, simple React UI is sufficient; backend correctness is the priority.
- **Cloud deployment:** working application using Docker containers on Google Compute Engine VM(s), with documented local startup and reproducible deployment approach.

### Correct reservation behavior (core invariant)

For each listing, `active confirmed capacity + active unexpired pending holds <= listing total capacity` at all times. PostgreSQL must be the source of truth for capacity. Use database transactions and a safe conditional-update or locking strategy. Redis is **not** the authoritative reservation/lock store. Avoid duplicate waitlist offers under retries or concurrent workers. State transitions must be validated and idempotent where applicable.

**Lifecycle to specify in plan:** `AVAILABLE -> PENDING -> CONFIRMED`, or `PENDING -> EXPIRED/CANCELLED`, with released capacity allocated fairly to an eligible waitlisted request. Define how expired holds are handled if the periodic worker has not yet run, how waitlist offers reserve capacity, and how retries avoid duplicate actions. This design needs to be settled before coding.

## 4. Proposed stack and concrete roles

| Component/category | Technology | Purpose |
|---|---|---|
| Frontend | React + TypeScript + Tailwind CSS | Simple listing and reservation UI |
| REST/API | Python + FastAPI | Validate and process synchronous user operations |
| Relational database | PostgreSQL | Users, listings, capacities, reservations, waitlists, notification records; transactional correctness |
| Message queue | RabbitMQ | Deliver asynchronous events/tasks for waitlist updates and in-app notifications |
| Background programs | Small Python worker/consumer + periodic expiry checker | Process queue events, expire holds, update state safely |
| Key-value store | Redis | Cache selected frequently read listing data; invalidate on changes |
| Encoding | JSON | REST requests/responses and message payloads |
| Packaging/local dev | Docker + Docker Compose | Reproducible local services |
| Cloud compute | Google Compute Engine | Host containerized services; start with minimal affordable VM layout |
| Object storage | Google Cloud Storage | Uploaded listing images (basic integration; not image analysis) |
| Testing | Pytest and Locust | Functional/concurrency tests, controlled API load |

The course requires **at least 4 datacenter component categories**; the proposal plans **7**: message encoding, APIs, message queue, database, key-value store, VM/containers, object storage. The goal is to integrate them **meaningfully**, not install technologies that do nothing.

**Architecture communication:** Browser/React -> FastAPI; FastAPI <-> PostgreSQL (transactions); FastAPI <-> Redis (cached listing reads); FastAPI <-> Cloud Storage (image upload/retrieval); API publishes to RabbitMQ; Python consumer reads messages and uses PostgreSQL for waitlist transitions/notification records; separate periodic expiry job checks PostgreSQL and initiates the same release/promotion flow. Workers should not be depicted as owning Cloud Storage or Redis-based reservation holds.

**Deployment realism:** Original proposal suggests approximately 2–3 small Compute Engine VMs *subject to resource availability*, not a mandatory minimum. Begin with Docker Compose locally; choose the simplest cloud deployment that can demonstrate components communicating. Avoid Kubernetes, elaborate orchestration, dozens of services, or per-component VMs. GCS is a managed service, not a container on our VM.

**Messaging reliability:** Avoid promising exactly-once delivery. Prefer robust at-least-once handling, acknowledgments/retries, idempotent database operations, and a clearly explained strategy for DB-write/message-publish consistency. Choose the simplest approach that meets the MVP's correctness needs and clearly flag any remaining limitation. Do not silently assume an elaborate outbox/event architecture is mandatory.

## 5. Scope guardrails

### MVP only — do not build until the core works

- **Optional enhancements:** timed bidding, two-sided completion confirmation, AI-assisted categorization/description, location-based discovery, ridesharing/ticket exchange or age/community-specific use cases, comparisons of multiple coordination strategies, extensive scaling experiments.
- **Explicitly out of scope:** real payment processing, production identity verification/OAuth, delivery logistics, complex chat/social features, full geospatial routing, recommendation engines, Kubernetes, large microservice fleet, distributed lock-manager requirement, sophisticated observability dashboards.
- Basic auth or demo-user identity is an implementation decision; recommend the lowest-cost solution that still prevents users from modifying each other's reservations in normal demo flows.

### Implementation priority

1. **A working end-to-end MVP demo** with persistent data, safe reservations, and status changes.
2. **Actual RabbitMQ -> worker processing** and periodic expiration / waitlist behavior.
3. **Reproducible Docker Compose setup**, seeded demo data, simple frontend.
4. **Cloud deployment on GCE**, reliable run instructions.
5. **Meaningful Redis and GCS integration**, then core tests and measured performance (parallelize where sensible).
6. Optional enhancements only if everything above is stable.

If a commitment cannot realistically fit, **flag it explicitly** with impact on course-component coverage; do not quietly omit it or claim it is complete.

## 6. Practical design choices for Codex to propose (not yet fixed)

- Repository structure for `frontend/`, `backend/`, workers, deployment/config, tests, and seed scripts; avoid unnecessary abstractions.
- Database entities and constraints: users (or demo accounts), listings, reservation/hold states, waitlist ordering, notifications. Clarify quantity versus capacity, one seat versus multiple quantities, and whether slot-based services need distinct availability rows.
- Atomic reservation API design, `confirm`, `cancel`, `join-waitlist`, `my-reservations`, and read endpoints; REST/JSON shape and error codes.
- Expiration strategy: a single periodic polling worker or simple scheduler, state transition ownership, and safeguards for concurrent updates.
- RabbitMQ event schema, message acknowledgments, retries and duplicate-message behavior.
- Cache keys and invalidation strategy. Avoid caching authoritative availability in a way that could enable overbooking.
- Google Cloud Storage integration and simple local development fallback/credentials setup.
- Lightweight UI routes/screens and minimal identity approach.
- Docker Compose health checks, service startup order, environment variables, secrets handling, migrations, seeding, and README commands.
- Concrete GCE topology and minimal cost/resource assumptions, without inventing verified quotas or deployments.

## 7. Realistic validation and debugging

The team's submitted proposal commits to a few focused evaluations, not a production-scale SLO:

- **Functional:** create/view listings, reserve, confirm, cancel, waitlist, expiration, and notifications.
- **Concurrency correctness:** send simultaneous reservations for a limited-capacity listing and assert there is **no overbooking**. Start with a modest reproducible test; state the load clearly.
- **Async:** test that cancelled/expired holds release availability and lead to one appropriate waitlist offer/notification; duplicate event/retry should not double-allocate.
- **Performance:** basic Locust runs for reservation/listing endpoints; record response latency and throughput at a couple controlled load levels. Do **not** promise unverified TPS or 1,000-user capacity.
- **Caching:** compare one listing-read path with and without Redis, if integration is ready.
- **Optional failure test:** stop/restart a worker with pending messages and inspect recovery if time permits.
- **Debug:** FastAPI/Docker logs, PostgreSQL queries, RabbitMQ Management UI, Redis inspection, Pytest and Locust. Include simple IDs in logs when helpful.
- **Data:** Python-generated users/listings/reservations/waitlist entries and a few curated demo examples. No external dataset or machine-learning training is necessary.

The plan must specify runnable verification commands and what result constitutes success, without manufacturing test outcomes.

## 8. Final-course rubric — context for project implementation priorities

**This section is only for prioritization. Do not plan or write slides, video, or report in this Codex task.** The team will handle these later.

- **Working demo is required.** The finished system must make it easy to demonstrate listings, reservation coordination, async workers, and what workload it handles.
- **Must be able to explain:** actual components/hardware, why each component was selected (pros/cons), the real communication paths, debugging and tests, measured capabilities and bottlenecks. Favor an honest working prototype over unsupported scaling claims.
- **GitHub code required:** include all source and a README with clear run/deploy instructions. List **both team members** prominently. Add repository access for `elgoodm`, `rezwan09`, and `VedMulik`.
- **Submission mechanics (later, not now):** one teammate submits the written report; video (4–7 minutes with demo) and repo links go in submission comments. Video ~75% and written report ~25% of assignment; missing code causes 20% deduction. The provided raw rubric subpoints should not be interpreted as new engineering features.

## 9. First Codex action — PLANNING ONLY

1. Read this file and `docs/DCSC_Project_Proposal_Fall26.pdf` if present. If PDF access is unavailable, use this file as the working summary and flag that the proposal itself was not inspected.
2. Inspect existing repository structure and code **without changing files** except the plan file requested below.
3. Identify which project decisions are already specified, which are assumptions, and which require team approval. Flag any important inconsistencies.
4. Produce a **prioritized and dependency-aware implementation plan** that is realistic for a two-person team. Assume the codebase may be empty; state what is already done rather than assuming it exists.
5. Break work into small milestones with: purpose; concrete files/services; key endpoints/data changes; local run/test commands; acceptance criteria; and likely blockers.
6. Include a **minimum viable finish line** and a **reduced-scope fallback** that maximizes a correct runnable service and four+ genuinely integrated DCSC categories. Explicitly call out what would be cut and why.
7. Suggest a division of tasks for two contributors where useful, plus safe integration checkpoints. No assumption of simultaneous parallel work.
8. Address critical bugs/risks before cosmetics: overbooking, racing expiry and confirmation, duplicate waitlist promotions, worker crashes, database/queue consistency, and configuration.
9. Write the result as `IMPLEMENTATION_PLAN.md` in repository root. Keep it direct, implementation-ready, and not overengineered.
10. **Stop there. Do not generate source code, install packages, launch cloud resources, create accounts, or begin implementation.** Wait for team approval.

## 10. Deliverables to plan for (software only)

- Runnable application with simple UI and minimal API endpoints.
- Consistent PostgreSQL reservations and waitlists.
- RabbitMQ consumer and expiry processing.
- Redis cache integration and basic GCS images after the core application is stable.
- Docker Compose reproducibility; cloud deployment on GCE.
- Seed/test scripts, basic automated tests, optional Locust runs.
- README explaining setup, configuration, run/deployment steps, team members, and known limitations.

**Quality bar:** Show a working system and explain its real limitations. Do not falsely state that functionality, testing, or cloud deployment is complete before it has been verified.
