-- Maktabah Al-Irshad — migration 003_admin_panel
-- Adds the admin-panel tables: uploaded_files (file manager + bulk upload
-- registry) and admin_activity (audit log). Idempotent: safe to re-run.

-- ---------------------------------------------------------- uploaded_files
CREATE TABLE IF NOT EXISTS uploaded_files (
    id            SERIAL PRIMARY KEY,
    filename      TEXT NOT NULL,
    original_path TEXT NOT NULL,
    section       TEXT NOT NULL
                    CHECK (section IN ('biography', 'audio', 'video',
                                       'books', 'articles', 'testimonials')),
    mime          TEXT,
    size_bytes    BIGINT,
    sha256        TEXT NOT NULL,
    status        content_status NOT NULL DEFAULT 'draft',
    linked_type   TEXT CHECK (linked_type IS NULL OR linked_type IN (
                    'audio', 'video', 'book', 'article', 'testimonial',
                    'biography_chapter', 'biography_attachment')),
    linked_id     INTEGER,
    uploaded_by   TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS uploaded_files_section_idx ON uploaded_files (section);
CREATE INDEX IF NOT EXISTS uploaded_files_sha256_idx ON uploaded_files (sha256);
CREATE INDEX IF NOT EXISTS uploaded_files_status_idx ON uploaded_files (status);
CREATE INDEX IF NOT EXISTS uploaded_files_linked_idx ON uploaded_files (linked_type, linked_id);
-- Duplicate = same content hash in the same section: enforce at the DB level
-- so a bulk re-upload can never store a second copy.
CREATE UNIQUE INDEX IF NOT EXISTS uploaded_files_sha256_section_uidx
    ON uploaded_files (sha256, section);

-- ----------------------------------------------------------- admin_activity
CREATE TABLE IF NOT EXISTS admin_activity (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER REFERENCES users (id) ON DELETE SET NULL,
    username    TEXT,
    action      TEXT NOT NULL,
    entity_type TEXT,
    entity_id   INTEGER,
    detail      TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS admin_activity_created_idx ON admin_activity (created_at DESC);
CREATE INDEX IF NOT EXISTS admin_activity_user_idx ON admin_activity (username);
CREATE INDEX IF NOT EXISTS admin_activity_entity_idx ON admin_activity (entity_type, entity_id);
