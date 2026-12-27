SPEC.md — Travel Mate P0 Architecture, Schema & API Contract

1. Local Infrastructure (infrastructure/docker/docker-compose.yml)

db: postgis/postgis:16-3.4 (PostgreSQL 16 + PostGIS, port 5432)

redis: redis:7-alpine (Cache + Celery broker/backend, port 6379)

minio: minio/minio:latest (S3-compatible object storage for photos & raw imports, ports 9000/9001)

backend: FastAPI (Python 3.11+, uvicorn, port 8000)

worker: Celery worker (backend/app/workers) consuming from Redis

admin: Next.js 14+ (App Router, TypeScript, Tailwind CSS, port 3000)

2. Database Schema (PostgreSQL + PostGIS, UTC Timestamps, Backend UUIDs)

destinations

Column

Type / Constraint

Notes

id

UUID PK

Backend-generated

name

TEXT NOT NULL

Display name

district

TEXT NOT NULL

Pilot: Kandy, Nuwara Eliya, Galle

description

TEXT NULL

Reviewed description

location

GEOGRAPHY(POINT, 4326) NOT NULL

GIST spatial index

entrance_location

GEOGRAPHY(POINT, 4326) NULL

Routing target if known (falls back to location)

fee_status

ENUM('free','paid','unknown') NOT NULL

unknown must never match free

fee_amount_lkr

NUMERIC(10,2) NULL

Nullable; never use 0 for unknown

opening_hours

JSONB NULL

Standardized schedule or NULL

facilities

JSONB NULL

Array of strings (e.g., ["parking", "toilets"])

accessibility

JSONB NULL

Verified accessibility flags or NULL

seasonal_info

TEXT NULL

Seasonal notices/closures

contact_info

TEXT NULL

Official contact

verification_status

ENUM('pending','verified','rejected') NOT NULL

Default pending

data_quality_score

FLOAT NOT NULL DEFAULT 0.0

Normalized 0.0–1.0

imported_at

TIMESTAMPTZ NOT NULL

Ingestion timestamp

verified_at

TIMESTAMPTZ NULL

Last human verification timestamp

Supporting Tables

categories: id (UUID PK), name (TEXT UNIQUE), slug (TEXT UNIQUE), parent_id (UUID FK NULL).

Initial 8 categories: nature-waterfalls, beaches, historical-cultural, religious-sites, parks-recreation, adventure, restaurants-cafes, museums-galleries.

destination_categories: Composite PK (destination_id, category_id).

destination_photos: id (UUID PK), destination_id (FK), object_key (TEXT NULL), source_url (TEXT NULL), license (TEXT NOT NULL), attribution (TEXT NULL).

sources: id (UUID PK), destination_id (FK), source_name (TEXT NOT NULL), source_url (TEXT NULL), license (TEXT NOT NULL), observed_at (TIMESTAMPTZ NULL), raw_payload (JSONB NULL).

route_cache: cache_key (TEXT PK), destination_id (FK), travel_mode (TEXT), provider (TEXT), duration_seconds (INT), distance_meters (INT), expires_at (TIMESTAMPTZ NOT NULL). (Hot cache in Redis; persistent fallback/audit in PostgreSQL.)

audit_logs: id (UUID PK), actor (TEXT NOT NULL), action (TEXT NOT NULL), entity_type (TEXT), entity_id (UUID), before_state (JSONB), after_state (JSONB), created_at (TIMESTAMPTZ NOT NULL).

data_import_jobs: id (UUID PK), region (TEXT), status (ENUM 'queued','running','completed','failed'), total_records (INT), valid_records (INT), duplicate_flags (INT), error_summary (JSONB), created_at (TIMESTAMPTZ), completed_at (TIMESTAMPTZ NULL).

3. Search, Routing & Ranking Pipeline

Execution order for POST /api/v1/search:

Validate: latitude [-90, 90], longitude [-180, 180], radius_km (0, 100], max_travel_minutes (0, 600] (optional), travel_mode in {walking, driving, cycling}, fee_type in {free, paid, both}, limit [1, 50], offset >= 0.

Spatial + Structured Filter (PostGIS): ST_DWithin(location, origin, radius_km * 1000) AND verification_status = 'verified' AND strict category/fee/keyword filters (fee_type = 'free' matches ONLY fee_status = 'free').

Route Resolution: Check Redis → route_cache using key {origin_cell_3dp}:{dest_id}:{travel_mode}:{provider}:{data_ver}. Batch uncached candidates via RoutingProvider.get_matrix(...) (OpenRouteService in prod, MockRoutingProvider in tests).

Failure Handling: If routing fails for all/some candidates, return completeness: "unavailable" or "partial" with routing_error metadata. Never fabricate durations.

Time Filter: Exclude any candidate with travel_minutes > max_travel_minutes.

Rule-Based Ranking (Guest P0, $w_u = 0$):


$$S = w_t T + w_c C + w_q Q + w_f F$$


Default auto-normalized weights when no user preferences exist: w_t = 0.367 (travel-time suitability), w_c = 0.267 (category relevance), w_q = 0.211 (data quality), w_f = 0.155 (freshness). All factors normalized [0, 1].

Explainability: Build match_reasons: list[str] (e.g., "Within your 10 km radius", "Estimated 20 min by cycling (within 30 min limit)", "Matches Nature and waterfalls", "Free entrance").

Paginate after eligibility and ranking.

4. P0 REST API Contract (/api/v1)

All errors return: {"error_code": "STRING", "message": "STRING", "request_id": "UUID"} using HTTP 400/422, 401/403, 404, 429, 503.

POST /api/v1/search

Request: { latitude, longitude, keyword?, radius_km, max_travel_minutes?, travel_mode, fee_type, categories?, limit, offset }

Response: { total, limit, offset, completeness: "complete"|"partial"|"unavailable", results: [{ id, name, district, categories, distance_km, travel_minutes, travel_mode, fee_status, fee_amount_lkr, verification_status, verified_at, latitude, longitude, match_reasons, score }], suggestions?: string[] }

GET /api/v1/nearby

Query: latitude, longitude, radius_km=10, travel_mode=driving, limit=20, offset=0.

Uses the same validated pipeline with default radius_km=10, all categories, fee_type="both".

GET /api/v1/destinations/{id}

Returns full verified destination details (including sources, photos, opening_hours, facilities, accessibility, seasonal_info, verified_at) or 404.

GET /api/v1/categories — Returns [{ id, name, slug, parent_id }].

POST /api/v1/routes/estimate — { origin_lat, origin_lng, destination_id, travel_mode } → { duration_minutes, route_distance_km, provider, estimated_at, cached }.

Admin Endpoints (require X-Admin-API-Key header in P0):

GET /api/v1/admin/review-queue (filter by status=pending|verified|rejected, district, duplicate_flagged)

POST /api/v1/admin/destinations (create destination + audit log)

PATCH /api/v1/admin/destinations/{id} (edit fields, approve/reject, updates verified_at on approval, writes audit_logs)

POST /api/v1/admin/imports (queues Celery pilot ETL job for Kandy, Nuwara Eliya, or Galle)

GET /api/v1/admin/imports/{job_id} (returns data_import_jobs status & counts)

GET /api/v1/admin/stats (counts: total, verified, pending, needs_updating)