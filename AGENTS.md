AGENTS.md — Travel Mate (VCOS Controlled Execution)

1. Project Identity & Roles

Project: Travel Mate — Location-aware individual destination discovery platform for Sri Lanka.

Product Owner (Human): Final authority on scope, architecture, and merges to main.

VCOS Orchestrator (Gemini): Maintains AGENTS.md, SPEC.md, TASKS.md, scopes single-slice prompts, and verifies outputs.

Coding Agent (Antigravity): Implements strictly one scoped task (T-XX) per session on its own branch.

Independent Reviewer (Claude): Reviews diffs for defects, filter-logic bugs, and security issues.

2. Confirmed Decisions (Locked by Product Owner)

D-001 (Scope): P0-only MVP. Build only the 8 P0 features (Explore Near Me, Filtered Search, Destination Details, Travel-Time Estimation, Interactive Map + List, Explainable Rule-Based Ranking, Pilot Data Pipeline, Admin Dashboard). DO NOT build P1/P2 features (user accounts/login, saved places, community submissions, RAG AI assistant, pgvector, ML training, multi-destination itineraries, offline mode, public transit).

D-002 (Stack): Full proposed stack: Flutter + MapLibre (mobile), FastAPI modular monolith (backend), PostgreSQL + PostGIS (DB), Redis + Celery (cache & background jobs), MinIO/S3 (object storage), OpenRouteService behind a routing abstraction, Next.js (admin dashboard), Docker Compose (local dev).

D-003 (Pilot Region): Kandy, Nuwara Eliya, and Galle districts (Sri Lanka).

D-004 (Bootstrap): Starting from scratch in T-01.

3. Non-Negotiable Integrity Invariants

Violating any invariant below fails verification immediately:

Strict Filter Compliance: Every exact-match result must satisfy all selected filters. Never silently relax filters.

Honest Unknowns: fee_status = 'unknown' must never match fee_type = 'free'. Nullable fields represent unknown values, never 0 or false.

No Fabricated Routes: If the routing provider fails or times out, return an explicit unavailable or partial status. Never invent durations or mark an unverified route as an exact match.

Verification Separation: Never conflate imported_at with verified_at. Only verification_status = 'verified' records appear in public search/nearby results.

Explainable Output: Every search result must return factual match_reasons derived strictly from verified fields and computed travel time.

Backend Role Enforcement: Admin endpoints must enforce admin auth (API key or admin JWT for P0) on the backend, never UI-only hiding.

4. Antigravity Execution & Token-Efficiency Rules

One Task = One Branch: Create feat/t-XX-<short-slug> from main. Never commit directly to main.

Stay in Scope: Only create or edit files explicitly listed in the active task prompt. Do not refactor unrelated modules.

Read Selectively: Read AGENTS.md + only the referenced section of SPEC.md for your current task.

Mock First: All automated tests must use mocked routing responses and local fixtures—never call live OpenRouteService APIs in pytest.

Verification Gate: Run ./scripts/check.sh (lint, typecheck, unit/integration tests) and confirm 0 errors before finishing a task.

Hard 2-Strike Rule: If a test or build error is not resolved after 2 fix attempts, STOP immediately, do not loop, and report the exact error output to the Product Owner / VCOS Orchestrator.

Secrets Hygiene: Never commit .env, API keys, credentials, or large raw datasets to Git.

5. Repository Layout

travel-mate/
├── AGENTS.md
├── docs/
│   ├── SPEC.md
│   └── TASKS.md
├── scripts/
│   └── check.sh
├── infrastructure/
│   └── docker/              # docker-compose.yml, Dockerfiles
├── backend/
│   ├── app/
│   │   ├── api/v1/          # FastAPI routers
│   │   ├── core/            # config, db, redis, s3, auth, errors
│   │   ├── models/          # SQLAlchemy + GeoAlchemy2 models
│   │   ├── schemas/         # Pydantic v2 request/response schemas
│   │   ├── repositories/    # PostGIS & DB access
│   │   ├── services/        # search, routing, recommendations, admin
│   │   └── workers/         # Celery app & import tasks
│   ├── migrations/          # Alembic migrations
│   └── tests/               # pytest unit & integration tests
├── pipelines/               # Pilot OSM/official ingestion, cleaning, dedup
├── data/
│   └── reference/           # Small curated pilot seed JSON (Kandy, Nuwara Eliya, Galle)
└── apps/
    ├── mobile/              # Flutter + MapLibre app
    └── admin/               # Next.js Admin Dashboard
