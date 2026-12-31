# Modular monolith with FastAPI, Next.js, PostgreSQL/PostGIS, and Redis

We structured NearBite as a two-app monorepo (`backend/` in Python FastAPI and `frontend/` in Next.js App Router with TypeScript and Tailwind CSS), backed by PostgreSQL + PostGIS and Redis in Docker Compose. A clean modular monolith gives strict RBAC, server-side pricing validation, and clear module boundaries without microservice deployment overhead while remaining ready to extract the AI pipeline later.

For local testing and zero-container developer setups, the database layer runs cleanly on SQLite via SQLAlchemy 2.0 using an in-process Haversine distance filter behind the same `GeoRepository` seam that executes PostGIS `ST_DWithin` / `ST_Distance` queries in PostgreSQL.
