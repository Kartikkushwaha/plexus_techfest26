-- techFEST'26 certificate website. Runs automatically when the backend starts.
-- All tables start with tf_ so they never clash with tables from an older version.

CREATE TABLE IF NOT EXISTS tf_participants (
    id         SERIAL PRIMARY KEY,
    name       TEXT NOT NULL,
    email      TEXT NOT NULL DEFAULT '',
    phone      TEXT NOT NULL,
    phone10    TEXT NOT NULL,                 -- last 10 digits, used for matching
    college    TEXT NOT NULL DEFAULT '',
    event      TEXT NOT NULL,
    added_by   TEXT NOT NULL DEFAULT 'import', -- import / manual / request
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (phone10, event)
);

-- 1. Everyone who downloaded a certificate
CREATE TABLE IF NOT EXISTS tf_downloads (
    participant_id INTEGER PRIMARY KEY,
    name           TEXT NOT NULL,
    email          TEXT NOT NULL,
    event          TEXT NOT NULL,
    first_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    times          INTEGER NOT NULL DEFAULT 1
);

-- 2. People who could not download. The admin panel shows them after 3 failed tries.
CREATE TABLE IF NOT EXISTS tf_access_requests (
    id         SERIAL PRIMARY KEY,
    device     TEXT NOT NULL,
    name       TEXT NOT NULL,
    phone      TEXT NOT NULL,
    event      TEXT NOT NULL,
    email      TEXT NOT NULL DEFAULT '',
    college    TEXT NOT NULL DEFAULT '',
    tries      INTEGER NOT NULL DEFAULT 1,
    entries    JSONB NOT NULL DEFAULT '[]',   -- everything typed in each try
    status     TEXT NOT NULL DEFAULT 'pending', -- pending / granted / dismissed / solved
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX IF NOT EXISTS tf_requests_open ON tf_access_requests (device) WHERE status = 'pending';

-- 3. Everyone who clicked "Thank you" on the last page
CREATE TABLE IF NOT EXISTS tf_thank_you (
    participant_id INTEGER PRIMARY KEY,
    name           TEXT NOT NULL,
    event          TEXT NOT NULL,
    clicked_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Certificate templates. key '' is the default, otherwise the event name.
CREATE TABLE IF NOT EXISTS tf_templates (
    key        TEXT PRIMARY KEY,
    data       BYTEA NOT NULL,
    mime       TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
