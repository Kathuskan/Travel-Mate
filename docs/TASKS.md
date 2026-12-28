TASKS.md — Travel Mate P0 Build Plan (14 Atomic Slices)

Each task runs in a fresh Antigravity session on branch feat/t-XX-<slug>.
Do not start a task until its dependencies pass ./scripts/check.sh and are merged to main.

Phase 1 — Foundation & Data Layer

[x] T-01: Repo Bootstrap & Docker Stack

Scope: Create repo folder tree, infrastructure/docker/docker-compose.yml (PostGIS, Redis, MinIO, FastAPI, Celery), .env.example, backend/pyproject.toml, minimal FastAPI /health endpoint, and scripts/check.sh (ruff + pytest).

Done when: docker compose up -d starts healthy DB/Redis/MinIO and ./scripts/check.sh passes.

[x] T-02: PostGIS Database Schema & Alembic Migrations

Scope: SQLAlchemy + GeoAlchemy2 models for all P0 tables (SPEC.md §2), initial Alembic migration, seed script for the 8 categories.

Done when: Migration applies cleanly to PostGIS, GIST index exists on destinations.location, and schema tests pass.

[x] T-03: Pilot Seed Dataset & ETL Pipeline (Kandy, Nuwara Eliya, Galle)

Scope: Curated pilot seed JSON (~30 verified real places across Kandy, Nuwara Eliya, Galle with honest unknown fields where applicable), ETL cleaner/validator/duplicate-detector (proximity + name similarity), Celery import task, and MinIO raw-file archival.

Done when: Import pipeline flags invalid coords, negative fees, and near-duplicates; unit + integration tests pass.

Phase 2 — Core Backend Search, Routing & Ranking

[x] T-04: Routing Abstraction, Mock Provider & Dual-Layer Cache

Scope: RoutingProvider interface, MockRoutingProvider, OpenRouteServiceProvider (walking/driving/cycling matrix + timeout handling), Redis + route_cache lookup/expiry, POST /api/v1/routes/estimate.

Done when: Cache hits bypass provider; simulated provider timeout returns clean 503 / unavailable without fabricating duration.

[x] T-05: Spatial Search, Strict Filtering & Rule-Based Ranking

Scope: POST /api/v1/search, GET /api/v1/nearby (10 km default), GET /api/v1/destinations/{id}, GET /api/v1/categories, weighted ranking ($S = w_t T + w_c C + w_q Q + w_f F$), factual match_reasons, and empty-result suggestions.

Done when: Acceptance tests pass: 8 km / 35-min place excluded from 30-min search; unknown fee never matches free; unverified places excluded.

[x] T-06: Admin API & Audit Logging

Scope: X-Admin-API-Key guard, /api/v1/admin/review-queue, POST/PATCH /api/v1/admin/destinations, /api/v1/admin/imports, /api/v1/admin/stats, automatic audit_logs before/after snapshots.

Done when: Unauthenticated admin requests return 401/403; approving sets verified_at (distinct from imported_at) and writes an audit log.

Phase 3 — Next.js Admin Dashboard

[x] T-07: Admin Dashboard Scaffold & Stats Overview

Scope: Next.js (App Router + TypeScript + Tailwind) in apps/admin/, API client, summary cards (Total, Verified, Pending, Needs Updating), and review queue table.

Done when: Dashboard renders live data from FastAPI and builds cleanly (npm run build).

[x] T-08: Destination Verification, Editing & Import Trigger UI

Scope: Destination detail/edit drawer, Approve/Reject buttons, duplicate comparison view, and Pilot Import trigger panel with job status polling.

Done when: Admin can approve a pending destination and immediately see it appear in POST /api/v1/search.

Phase 4 — Flutter Mobile App (Android / iOS)

[x] T-09: Flutter App Scaffold, Theme, Navigation & API Client

Scope: Flutter app in apps/mobile/ with bottom nav (Home, Explore Map), floating Near Me button, typed Dio/HTTP API client, and state management (Riverpod/Provider).

Done when: flutter analyze and flutter test pass; app fetches /api/v1/categories cleanly.

[x] T-10: Home Screen, Location Selector & Filter Bottom Sheet

Scope: GPS permission flow + manual location picker (Kandy / Nuwara Eliya / Galle presets + coordinates), search bar, 6 core filter chips, clear Radius vs. Travel Time distinction, and category tiles.

Done when: Denying GPS cleanly falls back to manual selection; widget tests pass.

[x] T-11: Search Results List, Match Reasons & Empty/Error States

Scope: Destination cards with distance, estimated one-way time, fee badge (Unknown shown honestly), match_reasons chips, skeleton loaders, empty-filter suggestions, and routing-unavailable retry banner.

Done when: All empty/loading/error states from Section 16.6 render accurately in widget tests.

[x] T-12: Interactive MapLibre View & List/Map Toggle

Scope: MapLibre map with current-location marker, destination markers, search radius overlay, destination preview card on tap, and List/Map switch.

Done when: Tapping a marker opens preview card; switching List ↔ Map preserves active filters.

[x] T-13: Destination Details Screen & Explore Near Me Flow

Scope: Full details screen (photos, description, fee, hours, facilities, accessibility, source + verified_at, external directions deep link) + floating Near Me 10 km discovery flow.

Done when: All 14 MVP acceptance criteria in Proposal Section 32 are testable end-to-end.

Phase 5 — Verification & Release Readiness

[x] T-14: End-to-End MVP Verification, Live ORS Smoke Test & CI

Scope: GitHub Actions CI workflow (.github/workflows/ci.yml), live OpenRouteService smoke test on Kandy/Nuwara Eliya/Galle routes, and full 14-point MVP acceptance audit.

Done when: CI is green and all 14 MVP acceptance criteria are verified with evidence.