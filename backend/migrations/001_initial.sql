-- Maktabah Al-Irshad — migration 001_initial
-- PostgreSQL 16. Creates the schema_migrations tracker, the content status
-- enum, users, and all content tables. Idempotent: safe to re-run.

CREATE TABLE IF NOT EXISTS schema_migrations (
    version     TEXT PRIMARY KEY,
    applied_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

DO $$ BEGIN
    CREATE TYPE content_status AS ENUM ('draft', 'review', 'published', 'archived');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- ---------------------------------------------------------------- users
CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'admin'
                    CHECK (role IN ('admin', 'editor', 'user')),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------ audio_items
CREATE TABLE IF NOT EXISTS audio_items (
    id               SERIAL PRIMARY KEY,
    title            TEXT NOT NULL,
    description      TEXT,
    topic            TEXT,
    duration_seconds INTEGER,
    file_path        TEXT,
    file_size        BIGINT,
    mime             TEXT,
    published_date   DATE,
    status           content_status NOT NULL DEFAULT 'draft',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS audio_items_status_idx ON audio_items (status);
CREATE INDEX IF NOT EXISTS audio_items_title_idx ON audio_items (title);

-- ------------------------------------------------------------ video_items
CREATE TABLE IF NOT EXISTS video_items (
    id               SERIAL PRIMARY KEY,
    title            TEXT NOT NULL,
    description      TEXT,
    duration_seconds INTEGER,
    file_path        TEXT,
    stream_url       TEXT,
    thumbnail_path   TEXT,
    file_size        BIGINT,
    mime             TEXT,
    published_date   DATE,
    status           content_status NOT NULL DEFAULT 'draft',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS video_items_status_idx ON video_items (status);
CREATE INDEX IF NOT EXISTS video_items_title_idx ON video_items (title);

-- ------------------------------------------------------------------ books
CREATE TABLE IF NOT EXISTS books (
    id             SERIAL PRIMARY KEY,
    title          TEXT NOT NULL,
    description    TEXT,
    author         TEXT,
    intro          TEXT,
    cover_path     TEXT,
    published_info TEXT,
    status         content_status NOT NULL DEFAULT 'draft',
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS books_status_idx ON books (status);
CREATE INDEX IF NOT EXISTS books_title_idx ON books (title);

CREATE TABLE IF NOT EXISTS book_volumes (
    id         SERIAL PRIMARY KEY,
    book_id    INTEGER NOT NULL REFERENCES books (id) ON DELETE CASCADE,
    volume_no  INTEGER NOT NULL,
    title      TEXT NOT NULL,
    file_path  TEXT,
    pages      INTEGER,
    file_size  BIGINT,
    mime       TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (book_id, volume_no)
);
CREATE INDEX IF NOT EXISTS book_volumes_book_idx ON book_volumes (book_id);

-- --------------------------------------------------------------- articles
CREATE TABLE IF NOT EXISTS articles (
    id             SERIAL PRIMARY KEY,
    title          TEXT NOT NULL,
    description    TEXT,
    body           TEXT,
    source         TEXT,
    issue_no       TEXT,
    page_no        TEXT,
    category       TEXT,
    pdf_path       TEXT,
    allow_download BOOLEAN NOT NULL DEFAULT TRUE,
    status         content_status NOT NULL DEFAULT 'draft',
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS articles_status_idx ON articles (status);
CREATE INDEX IF NOT EXISTS articles_category_idx ON articles (category);
CREATE INDEX IF NOT EXISTS articles_source_idx ON articles (source);

-- ----------------------------------------------------------- testimonials
CREATE TABLE IF NOT EXISTS testimonials (
    id           SERIAL PRIMARY KEY,
    person_name  TEXT NOT NULL,
    designation  TEXT,
    photo_path   TEXT,
    text         TEXT NOT NULL,
    approved     BOOLEAN NOT NULL DEFAULT FALSE,
    title        TEXT,
    description  TEXT,
    status       content_status NOT NULL DEFAULT 'draft',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS testimonials_status_idx ON testimonials (status);

-- ------------------------------------------------------ biography chapters
CREATE TABLE IF NOT EXISTS biography_chapters (
    id         SERIAL PRIMARY KEY,
    chapter_no INTEGER NOT NULL,
    title      TEXT NOT NULL,
    body       TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0,
    description TEXT,
    status     content_status NOT NULL DEFAULT 'draft',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (chapter_no)
);
CREATE INDEX IF NOT EXISTS biography_chapters_status_idx ON biography_chapters (status);

CREATE TABLE IF NOT EXISTS biography_attachments (
    id         SERIAL PRIMARY KEY,
    title      TEXT NOT NULL,
    description TEXT,
    file_path  TEXT,
    file_size  BIGINT,
    mime       TEXT,
    status     content_status NOT NULL DEFAULT 'draft',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS biography_attachments_status_idx ON biography_attachments (status);
