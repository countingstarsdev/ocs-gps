# ocs-gps

Counting Stars GPS database: schema, loader Worker and import scripts. Private repo.

- `db/schema.sql`: the Cloudflare D1 schema (database `ocs-gps`) as deployed 2026-12-06. Back end keeps every point; `v_been_*` views are the "where we have been" front end.
- `worker/worker.js`: loader Worker `ocs-gps-ingest` (routes `/v1/import`, `/v1/track`, `/v1/points`, `/v1/place`, `/v1/photos`, `/v1/finish`, `PUT /v1/archive/<sha256>.<ext>`). Bindings `DB`, `R2`, secret `LOAD_TOKEN`.
- `scripts/`: PC-side scripts. `load_gpx.py`, `load_ray.py` load GPX tracks (DeLorme, Raymarine per leg); `exif_scan.py`, `census2.py`, `ext.py` read photo metadata; `load_photos.py` loads it; `match.py`, `wp.py` match photos and waypoints to untimed legs.

## Rules

- The loader secret is never committed. Scripts read it from `~/scratch/.gpstoken` on the PC.
- Originals are never edited; the database is a rebuildable index. Raw copies live in R2 `ocs-live-private` (`archive/gps/`, `raw/`).
- Do not run ad hoc UPDATE or DELETE on `points`; use the `v_been_*` views.
- Inferred dates live in `leg_dating` (windows with basis and confidence) and never overwrite recorded times.

Design, decisions and status are in the Counting Stars Claude project (`claude/gps-database-design.md`, `claude/gps-data-home.md`, `claude/decisions.md`).
