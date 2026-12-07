-- ocs-gps D1 schema, as deployed 2026-12-06 (D1 id 4248b681-24fb-416d-81c9-352cdbca9002).
-- Design and reasons: gps-database-design.md in the Counting Stars Claude project.
-- Back end keeps every point; the v_been_* views are the "where we HAVE BEEN" front end.
-- points.flags bits: 1 low accuracy, 2 speed jump, 4 stationary duplicate, 8 clock suspect, 16 outside trip, 32 manual exclude, 64 privacy zone.
-- v_been_points hides flags 1+2+32 (mask 35).

CREATE TABLE schema_meta (version INTEGER NOT NULL, applied_at INTEGER NOT NULL);

CREATE TABLE vessels (id INTEGER PRIMARY KEY, slug TEXT NOT NULL UNIQUE, name TEXT NOT NULL, kind TEXT NOT NULL);

CREATE TABLE sources (id INTEGER PRIMARY KEY, slug TEXT NOT NULL UNIQUE, kind TEXT NOT NULL, owner TEXT NOT NULL DEFAULT 'bob', device TEXT, priority INTEGER NOT NULL DEFAULT 50, clock_offset_s INTEGER NOT NULL DEFAULT 0, notes TEXT, created_at INTEGER NOT NULL);

CREATE TABLE trips (id INTEGER PRIMARY KEY, slug TEXT NOT NULL UNIQUE, name TEXT NOT NULL, vessel_id INTEGER REFERENCES vessels(id), start_ts INTEGER NOT NULL, end_ts INTEGER NOT NULL, home_tz TEXT, notes TEXT);

CREATE TABLE imports (id INTEGER PRIMARY KEY, source_id INTEGER NOT NULL REFERENCES sources(id), origin_key TEXT NOT NULL UNIQUE, sha256 TEXT, bytes INTEGER, parser TEXT NOT NULL, parser_version TEXT NOT NULL, status TEXT NOT NULL, n_seen INTEGER NOT NULL DEFAULT 0, n_inserted INTEGER NOT NULL DEFAULT 0, n_dupe INTEGER NOT NULL DEFAULT 0, n_flagged INTEGER NOT NULL DEFAULT 0, t_min INTEGER, t_max INTEGER, error TEXT, started_at INTEGER, finished_at INTEGER);

CREATE TABLE tracks (id INTEGER PRIMARY KEY, import_id INTEGER REFERENCES imports(id), source_id INTEGER NOT NULL REFERENCES sources(id), trip_id INTEGER REFERENCES trips(id), vessel_id INTEGER REFERENCES vessels(id), kind TEXT NOT NULL DEFAULT 'recorded', mode TEXT NOT NULL DEFAULT 'unknown', name TEXT, t_start INTEGER, t_end INTEGER, n_points INTEGER NOT NULL DEFAULT 0, distance_m REAL, west REAL, south REAL, east REAL, north REAL, polyline TEXT, visibility TEXT NOT NULL DEFAULT 'private', created_at INTEGER NOT NULL, series TEXT, seg_no INTEGER);

CREATE TABLE points (id INTEGER PRIMARY KEY, track_id INTEGER NOT NULL REFERENCES tracks(id), source_id INTEGER NOT NULL REFERENCES sources(id), seq INTEGER NOT NULL, t INTEGER, t_basis TEXT NOT NULL DEFAULT 'recorded', lat REAL NOT NULL, lon REAL NOT NULL, alt REAL, hacc REAL, speed REAL, course REAL, motion TEXT, cell TEXT NOT NULL, flags INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'primary');

CREATE TABLE places (id INTEGER PRIMARY KEY, slug TEXT UNIQUE, name TEXT NOT NULL, kind TEXT NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL, radius_m INTEGER NOT NULL DEFAULT 1000, country TEXT, tz TEXT, aliases TEXT, source_id INTEGER REFERENCES sources(id), visibility TEXT NOT NULL DEFAULT 'private', cell TEXT NOT NULL, notes TEXT);

CREATE TABLE visits (id INTEGER PRIMARY KEY, trip_id INTEGER REFERENCES trips(id), place_id INTEGER NOT NULL REFERENCES places(id), kind TEXT NOT NULL, ordinal INTEGER, arrive_ts INTEGER, depart_ts INTEGER, tz TEXT, source_ref TEXT, note TEXT, UNIQUE (trip_id, kind, source_ref));

CREATE TABLE photos (id INTEGER PRIMARY KEY, sha256 TEXT NOT NULL UNIQUE, file_name TEXT NOT NULL, rel_path TEXT, source_id INTEGER NOT NULL REFERENCES sources(id), import_id INTEGER REFERENCES imports(id), taken_ts INTEGER, taken_local TEXT, tz_offset_min INTEGER, time_basis TEXT, lat REAL, lon REAL, alt REAL, gps_basis TEXT, gps_delta_s INTEGER, cell TEXT, camera TEXT, trip_id INTEGER REFERENCES trips(id), place_id INTEGER REFERENCES places(id), published_key TEXT, visibility TEXT NOT NULL DEFAULT 'private');

CREATE TABLE daily_summary (trip_id INTEGER NOT NULL REFERENCES trips(id), local_date TEXT NOT NULL, tz TEXT, t_first INTEGER, t_last INTEGER, n_points INTEGER, distance_m REAL, max_speed REAL, last_lat REAL, last_lon REAL, place_id INTEGER REFERENCES places(id), PRIMARY KEY (trip_id, local_date));

CREATE TABLE gazetteer (id INTEGER PRIMARY KEY, name TEXT NOT NULL, country TEXT, admin1 TEXT, lat REAL NOT NULL, lon REAL NOT NULL, population INTEGER, tz TEXT, cell TEXT NOT NULL);

CREATE TABLE privacy_zones (id INTEGER PRIMARY KEY, name TEXT NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL, radius_m INTEGER NOT NULL, action TEXT NOT NULL DEFAULT 'exclude_exports', active INTEGER NOT NULL DEFAULT 1);

-- Proposed dates for untimed (Raymarine) legs. Windows, not dates: never copied into points.t.
CREATE TABLE leg_dating (id INTEGER PRIMARY KEY, track_id INTEGER NOT NULL REFERENCES tracks(id), window_start INTEGER NOT NULL, window_end INTEGER NOT NULL, basis TEXT NOT NULL, confidence TEXT NOT NULL, evidence TEXT, status TEXT NOT NULL DEFAULT 'proposed', created_at INTEGER NOT NULL);

CREATE INDEX idx_gaz_cell ON gazetteer(cell);
CREATE INDEX idx_imports_sha ON imports(sha256);
CREATE INDEX idx_photos_cell ON photos(cell);
CREATE INDEX idx_photos_time ON photos(taken_ts);
CREATE INDEX idx_places_cell ON places(cell);
CREATE INDEX idx_points_cell ON points(cell, t);
CREATE INDEX idx_points_track ON points(track_id, t);
CREATE INDEX idx_tracks_trip ON tracks(trip_id, t_start);
CREATE INDEX idx_visits_time ON visits(arrive_ts);
CREATE UNIQUE INDEX uq_points_seq ON points(track_id, seq);
CREATE UNIQUE INDEX uq_points_timed ON points(source_id, t) WHERE t IS NOT NULL;

CREATE VIEW v_been_points AS SELECT * FROM points WHERE status = 'primary' AND (flags & 35) = 0 AND t IS NOT NULL;
CREATE VIEW v_been_tracks AS SELECT * FROM tracks WHERE kind = 'recorded';
CREATE VIEW v_been_visits AS SELECT * FROM visits WHERE kind IN ('detected','manual');
CREATE VIEW v_conflicts AS SELECT * FROM points WHERE status = 'conflict';
CREATE VIEW v_positions AS SELECT 'point' AS kind, t AS ts, lat, lon, track_id AS ref_id FROM v_been_points UNION ALL SELECT 'photo', taken_ts, lat, lon, id FROM photos WHERE lat IS NOT NULL AND visibility <> 'excluded';
CREATE VIEW v_trip_stats AS SELECT t.slug, t.name, COUNT(k.id) AS tracks, SUM(k.distance_m) / 1852.0 AS nautical_miles, MIN(k.t_start) AS first_ts, MAX(k.t_end) AS last_ts FROM trips t LEFT JOIN tracks k ON k.trip_id = t.id AND k.kind = 'recorded' GROUP BY t.id;
