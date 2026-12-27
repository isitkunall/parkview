-- Approved design R1, docs/schema.md
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT;

CREATE TABLE facility (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  is_open INTEGER NOT NULL DEFAULT 1 CHECK (is_open IN (0,1)),
  interval_min INTEGER NOT NULL DEFAULT 5 CHECK (interval_min IN (5,10)),
  current_layout INTEGER,
  current_batch INTEGER,
  version INTEGER NOT NULL DEFAULT 0
) STRICT;

CREATE TABLE layout (
  id INTEGER PRIMARY KEY,
  facility_id TEXT NOT NULL REFERENCES facility(id),
  version INTEGER NOT NULL,
  image_w INTEGER NOT NULL CHECK (image_w > 0),
  image_h INTEGER NOT NULL CHECK (image_h > 0),
  reference_sha256 TEXT NOT NULL,
  UNIQUE (facility_id, version),
  UNIQUE (facility_id, id)
) STRICT;

CREATE TABLE bay (
  facility_id TEXT NOT NULL REFERENCES facility(id),
  id TEXT NOT NULL,
  zone TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'ordinary' CHECK (kind IN ('ordinary','restricted')),
  PRIMARY KEY (facility_id, id)
) STRICT;

CREATE TABLE bay_shape (
  facility_id TEXT NOT NULL,
  layout_id INTEGER NOT NULL,
  bay_id TEXT NOT NULL,
  node_id TEXT NOT NULL,
  polygon_json TEXT NOT NULL CHECK (json_valid(polygon_json)),
  map_json TEXT NOT NULL CHECK (json_valid(map_json)),
  PRIMARY KEY (layout_id, bay_id),
  FOREIGN KEY (facility_id, layout_id) REFERENCES layout(facility_id, id),
  FOREIGN KEY (facility_id, bay_id) REFERENCES bay(facility_id, id),
  FOREIGN KEY (layout_id, node_id) REFERENCES node(layout_id, id)
) STRICT;

CREATE TABLE node (
  layout_id INTEGER NOT NULL REFERENCES layout(id),
  id TEXT NOT NULL,
  x REAL NOT NULL, y REAL NOT NULL,
  PRIMARY KEY (layout_id, id)
) STRICT;

CREATE TABLE lane (
  layout_id INTEGER NOT NULL,
  from_node TEXT NOT NULL,
  to_node TEXT NOT NULL,
  length REAL NOT NULL CHECK (length > 0),
  is_open INTEGER NOT NULL DEFAULT 1 CHECK (is_open IN (0,1)),
  PRIMARY KEY (layout_id, from_node, to_node),
  FOREIGN KEY (layout_id, from_node) REFERENCES node(layout_id, id),
  FOREIGN KEY (layout_id, to_node) REFERENCES node(layout_id, id)
) STRICT;

CREATE TABLE device (
  id TEXT PRIMARY KEY,
  facility_id TEXT NOT NULL REFERENCES facility(id),
  last_seq INTEGER NOT NULL DEFAULT 0,
  last_seen_ms INTEGER
) STRICT;

CREATE TABLE media (
  id INTEGER PRIMARY KEY,
  facility_id TEXT NOT NULL REFERENCES facility(id),
  kind TEXT NOT NULL CHECK (kind IN ('still','clip')),
  source TEXT NOT NULL CHECK (source IN ('operator','device','replay')),
  device_id TEXT REFERENCES device(id),
  sha256 TEXT NOT NULL,
  stored_name TEXT NOT NULL UNIQUE,
  original_capture_ms INTEGER NOT NULL,
  received_ms INTEGER NOT NULL,
  session_label TEXT,
  deleted_ms INTEGER,
  UNIQUE (facility_id, sha256, original_capture_ms),
  UNIQUE (facility_id, id)
) STRICT;

CREATE TABLE batch (
  id INTEGER PRIMARY KEY,
  facility_id TEXT NOT NULL,
  layout_id INTEGER NOT NULL,
  media_id INTEGER,
  slot_ms INTEGER NOT NULL,
  capture_ms INTEGER,
  frame_ms INTEGER,
  started_ms INTEGER NOT NULL,
  finished_ms INTEGER,
  status TEXT NOT NULL CHECK (status IN ('running','published','superseded','failed')),
  reason TEXT,
  method TEXT NOT NULL,
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, layout_id) REFERENCES layout(facility_id, id),
  FOREIGN KEY (facility_id, media_id) REFERENCES media(facility_id, id),
  CHECK (status <> 'published' OR (capture_ms IS NOT NULL AND finished_ms IS NOT NULL))
) STRICT;
CREATE UNIQUE INDEX one_running_batch ON batch(facility_id) WHERE status = 'running';
CREATE UNIQUE INDEX one_result_per_image ON batch(facility_id, media_id, frame_ms, layout_id, method)
  WHERE status IN ('published','superseded');
CREATE INDEX batch_recent ON batch(facility_id, capture_ms DESC);

CREATE TABLE observation (
  facility_id TEXT NOT NULL,
  batch_id INTEGER NOT NULL,
  bay_id TEXT NOT NULL,
  state TEXT NOT NULL CHECK (state IN ('vacant','occupied','uncertain')),
  score REAL,
  reason TEXT,
  PRIMARY KEY (batch_id, bay_id),
  FOREIGN KEY (facility_id, batch_id) REFERENCES batch(facility_id, id),
  FOREIGN KEY (facility_id, bay_id) REFERENCES bay(facility_id, id)
) STRICT;

CREATE TABLE bay_state (
  facility_id TEXT NOT NULL,
  bay_id TEXT NOT NULL,
  is_blocked INTEGER NOT NULL DEFAULT 0 CHECK (is_blocked IN (0,1)),
  recheck_after_ms INTEGER,
  PRIMARY KEY (facility_id, bay_id),
  FOREIGN KEY (facility_id, bay_id) REFERENCES bay(facility_id, id)
) STRICT;

CREATE TABLE visitor (
  id INTEGER PRIMARY KEY,
  cookie_hash TEXT UNIQUE,
  created_ms INTEGER NOT NULL
) STRICT;

CREATE TABLE allocation (
  id TEXT PRIMARY KEY,
  facility_id TEXT NOT NULL,
  bay_id TEXT NOT NULL,
  visitor_id INTEGER REFERENCES visitor(id),
  status TEXT NOT NULL CHECK (status IN
    ('held','active','cancelled','expired','released','moved','ended','closed_by_camera')),
  stay_min INTEGER NOT NULL CHECK (stay_min BETWEEN 15 AND 360),
  held_ms INTEGER NOT NULL,
  hold_expires_ms INTEGER NOT NULL,
  checked_in_ms INTEGER,
  departure_ms INTEGER,
  ended_ms INTEGER,
  version INTEGER NOT NULL DEFAULT 1,
  FOREIGN KEY (facility_id, bay_id) REFERENCES bay(facility_id, id),
  CHECK (hold_expires_ms > held_ms),
  CHECK (status <> 'active' OR (checked_in_ms IS NOT NULL AND departure_ms > checked_in_ms)),
  CHECK (status NOT IN ('held','active') OR visitor_id IS NOT NULL)
) STRICT;
CREATE UNIQUE INDEX one_owner_per_bay ON allocation(facility_id, bay_id)
  WHERE status IN ('held','active');
CREATE UNIQUE INDEX one_bay_per_visitor ON allocation(visitor_id)
  WHERE status IN ('held','active');

CREATE TABLE advance_request (
  id TEXT PRIMARY KEY,
  facility_id TEXT NOT NULL REFERENCES facility(id),
  visitor_id INTEGER REFERENCES visitor(id),
  code_hash TEXT UNIQUE,
  window_start_ms INTEGER NOT NULL,
  window_end_ms INTEGER NOT NULL,
  stay_min INTEGER NOT NULL CHECK (stay_min BETWEEN 15 AND 240),
  status TEXT NOT NULL CHECK (status IN ('pending','used','cancelled','lapsed')),
  allocation_id TEXT UNIQUE REFERENCES allocation(id),
  created_ms INTEGER NOT NULL,
  CHECK (window_end_ms - window_start_ms = 1800000),
  CHECK ((status = 'used') = (allocation_id IS NOT NULL))
) STRICT;

CREATE TABLE idempotency (
  visitor_id INTEGER NOT NULL REFERENCES visitor(id) ON DELETE CASCADE,
  key TEXT NOT NULL,
  body_hash TEXT NOT NULL,
  http_status INTEGER NOT NULL,
  response_json TEXT NOT NULL,
  created_ms INTEGER NOT NULL,
  PRIMARY KEY (visitor_id, key)
) STRICT;

CREATE TABLE lease (
  name TEXT PRIMARY KEY,
  owner TEXT NOT NULL,
  expires_ms INTEGER NOT NULL
) STRICT;

CREATE TABLE operator_session (
  token_hash TEXT PRIMARY KEY,
  created_ms INTEGER NOT NULL,
  last_used_ms INTEGER NOT NULL
) STRICT;

CREATE TABLE audit (
  id INTEGER PRIMARY KEY,
  at_ms INTEGER NOT NULL,
  actor TEXT NOT NULL CHECK (actor IN ('operator','device','system')),
  action TEXT NOT NULL,
  facility_id TEXT,
  detail TEXT
) STRICT;
