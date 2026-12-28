# Travel Mate (P0 MVP)

Location-aware destination discovery platform for Sri Lanka, focused on the three P0 pilot districts: **Kandy**, **Nuwara Eliya**, and **Galle**.

## Core P0 Features & Integrity Guarantees
- **Strict Filter Compliance:** Every exact-match result satisfies all selected filters (radius, max travel time, mode, fee type, categories, keyword). Filters are never silently relaxed.
- **Honest Unknowns:** `fee_status = "unknown"` never matches `fee_type = "free"`; nullable fields represent unknown values rather than `0` or `false`.
- **No Fabricated Routes:** If OpenRouteService fails or times out, the API returns explicit `503` (on `/routes/estimate`) or `completeness: "unavailable" | "partial"` (on `/search`) with `travel_minutes: null`.
- **Verification Separation:** `imported_at` is strictly separated from `verified_at`. Only `verification_status = "verified"` destinations appear in public discovery endpoints.
- **Explainable Rule-Based Ranking:** Every search result includes factual `match_reasons` derived from verified fields and computed travel time.
- **Backend-Enforced Admin Auth:** Admin endpoints require `X-Admin-API-Key` verified in constant time on the FastAPI backend and write `audit_logs` before/after snapshots.

---

## Repository Structure
```text
travel-mate/
├── backend/              # FastAPI + SQLAlchemy 2 + GeoAlchemy2 + Alembic + Celery
├── pipelines/            # Pure-Python pilot ETL (cleaner, validator, deduplicator, publisher)
├── data/reference/       # Curated 30-place pilot dataset (Kandy, Nuwara Eliya, Galle)
├── apps/admin/           # Next.js (App Router + TypeScript + Tailwind) Admin Dashboard
├── apps/mobile/          # Flutter + MapLibre mobile app (Android / iOS)
├── infrastructure/docker/# Docker Compose stack (PostGIS, Redis, MinIO, Backend, Worker, Admin)
├── scripts/              # check.sh and opt-in ors_smoke_test.py
└── docs/                 # SPEC.md, TASKS.md, MVP_ACCEPTANCE_AUDIT.md
```

---

## Quickstart

### 1. Local Infrastructure (Docker Compose)
Copy the environment template and start PostGIS, Redis, MinIO, FastAPI backend, Celery worker, and Admin dashboard:
```bash
cp .env.example .env
docker compose -f infrastructure/docker/docker-compose.yml up -d --build
```

Run database migrations and seed the 8 P0 categories:
```bash
alembic -c backend/migrations/alembic.ini upgrade head
PYTHONPATH=backend python -m app.core.seed_categories
```

Services:
- **FastAPI Backend:** `http://localhost:8000` (`GET /health`, OpenAPI docs at `/docs`)
- **Admin Dashboard:** `http://localhost:3000`
- **MinIO Console:** `http://localhost:9001` (S3 API on `9000`)

### 2. Backend Checks & Tests
Run Ruff linting (`backend/` and `pipelines/`) and the full Pytest suite (no live external APIs required):
```bash
./scripts/check.sh
```

### 3. Admin Dashboard (`apps/admin/`)
```bash
cd apps/admin
cp .env.example .env.local   # Configure server-side BACKEND_API_URL and ADMIN_API_KEY
npm install
npm run dev                  # http://localhost:3000
npm run lint && npm run build
```
> `ADMIN_API_KEY` is used strictly in Next.js server-side Route Handlers under `src/app/api/admin/` and is never exposed via `NEXT_PUBLIC_*`.

### 4. Flutter Mobile App (`apps/mobile/`)
```bash
cd apps/mobile
flutter pub get
flutter analyze
flutter test

# Run against local backend (use http://10.0.2.2:8000 on Android emulator)
flutter run \
  --dart-define=API_BASE_URL=http://localhost:8000 \
  --dart-define=MAP_STYLE_URL=https://tiles.openfreemap.org/styles/liberty
```

### 5. Opt-In Live OpenRouteService Smoke Test
Verifies live driving/walking/cycling matrix calls on real Kandy, Nuwara Eliya, and Galle routes. Exits cleanly (`0`) if `ORS_API_KEY` is unset:
```bash
ORS_API_KEY=<your_ors_key> python3 scripts/ors_smoke_test.py
```

---

## Documentation
- [AGENTS.md](AGENTS.md) — Project decisions, non-negotiable invariants, and workflow rules
- [docs/SPEC.md](docs/SPEC.md) — Architecture, PostGIS schema, ranking formula, and REST API contract
- [docs/TASKS.md](docs/TASKS.md) — 14-slice P0 build plan
- [docs/MVP_ACCEPTANCE_AUDIT.md](docs/MVP_ACCEPTANCE_AUDIT.md) — 14-point MVP acceptance traceability matrix
