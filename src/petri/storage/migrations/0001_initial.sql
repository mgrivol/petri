CREATE TABLE projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL
) STRICT;

CREATE TABLE plates (
    seq INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    project_id TEXT NOT NULL REFERENCES projects(id),
    label TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    filename TEXT NOT NULL,
    file_ref TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    exif_orientation INTEGER,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    created_at TEXT NOT NULL
) STRICT;
CREATE INDEX plates_by_project ON plates(project_id, seq);

CREATE TABLE revisions (
    seq INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    plate_id TEXT NOT NULL REFERENCES plates(id),
    parent_revision_id TEXT REFERENCES revisions(id),
    save_sequence INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('unstarted', 'draft', 'reviewed', 'unreviewable')),
    source TEXT CHECK (source IN ('manual', 'simulated')),
    roi TEXT NOT NULL,
    starting_markers TEXT NOT NULL DEFAULT '[]',
    -- Label and notes are copied here when the revision is frozen.
    label TEXT,
    notes TEXT,
    unreviewable_reason TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    reviewed_at TEXT
) STRICT;
CREATE INDEX revisions_by_plate ON revisions(plate_id, seq);

-- The applied operations only. Undone operations are removed.
CREATE TABLE corrections (
    revision_id TEXT NOT NULL REFERENCES revisions(id),
    position INTEGER NOT NULL,
    id TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('add', 'move', 'remove')),
    marker_id TEXT NOT NULL,
    before_x REAL,
    before_y REAL,
    after_x REAL,
    after_y REAL,
    PRIMARY KEY (revision_id, position),
    UNIQUE (revision_id, id)
) STRICT, WITHOUT ROWID;

-- Unused. It let the former web interface repeat a request safely.
CREATE TABLE receipts (
    request_id TEXT PRIMARY KEY,
    fingerprint TEXT NOT NULL,
    revision_id TEXT NOT NULL REFERENCES revisions(id),
    save_sequence INTEGER NOT NULL
) STRICT, WITHOUT ROWID;
