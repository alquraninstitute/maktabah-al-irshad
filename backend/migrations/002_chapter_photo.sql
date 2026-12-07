-- Maktabah Al-Irshad — migration 002_chapter_photo
-- Adds a nullable photo_path to biography_chapters so chapter photos
-- (uploaded via the biography_photo upload type) can be stored on the
-- chapter row. Idempotent: safe to re-run.

ALTER TABLE biography_chapters ADD COLUMN IF NOT EXISTS photo_path TEXT;
