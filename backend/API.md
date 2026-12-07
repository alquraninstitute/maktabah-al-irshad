# Maktabah Al-Irshad — API Contract (v1.1.0)

This is the frozen contract the Admin Panel and the frontend client build
against. Do not change paths, field names, or the pagination envelope
without agreement.

- **API base URL (dev):** `http://127.0.0.1:8000/api/v1`
- **Health:** `GET http://127.0.0.1:8000/health` → `{"status":"ok","db":"ok"}`
- **Swagger / OpenAPI:** `http://127.0.0.1:8000/docs`, `/openapi.json`
- **Media base:** `http://127.0.0.1:8000/media/<type>/<filename>`

## Conventions

- **Errors (all endpoints):** `{"detail": "..."}` with status
  `400` validation / `401` unauthenticated / `403` forbidden /
  `404` not found / `409` conflict / `413` file too large / `422` body invalid.
- **Pagination (every list endpoint):** query `?page=` (default `1`, min `1`)
  and `?per_page=` (default `20`, min `1`, max `100`).
  Response envelope:
  ```json
  {"items": [ ... ], "total": 12, "page": 1, "per_page": 20, "pages": 1}
  ```
- **Status values (every content table):** `draft | review | published | archived`.
- **Public reads only ever return `status = "published"`** — enforced in the
  API queries, not the frontend. A draft/review/archived item returns `404`
  on public detail endpoints. Testimonials additionally require
  `approved = true` publicly.
- **IDs** are integers (serial). **Timestamps** are ISO-8601 UTC.
- **Auth:** `Authorization: Bearer <access_token>` header. Tokens are JWT
  HS256, 8-hour expiry (`ACCESS_TOKEN_EXPIRE_MINUTES=480`).

## Auth

### POST /api/v1/auth/login
Request:
```json
{"username": "admin", "password": "<password>"}
```
Response `200`:
```json
{"access_token": "<jwt>", "token_type": "bearer"}
```
Wrong username/password → `401 {"detail": "Invalid username or password"}`.

### GET /api/v1/auth/me
Bearer required. Response `200`:
```json
{"id": 1, "username": "admin", "role": "admin", "created_at": "2026-12-06T...Z"}
```
No/invalid/expired token → `401`.

### POST /api/v1/auth/change-password
Bearer required (self). Request:
```json
{"current_password": "<old>", "new_password": "<new, min 8 chars>"}
```
Response `200`: `{"detail": "Password changed"}`. Wrong current → `401`.

### POST /api/v1/auth/admin/reset-password
Bearer + admin role. Request:
```json
{"username": "admin", "new_password": "<new, min 8 chars>"}
```
Response `200`: `{"detail": "Password reset for admin"}`. Unknown user → `404`.
**There is no email-based password reset.** If the admin password is lost,
run `python3 reset_admin_password.py <username>` on the server (see README).

## Public endpoints (no auth)

### GET /api/v1/audio — list audio (published only)
Query: `?q=&page=&per_page=`. `q` matches title / description / topic.
Item:
```json
{"id": 1, "title": "...", "description": "...", "topic": "Seerat",
 "duration_seconds": 123, "file_path": "uploads/audio/<file>.mp3",
 "file_size": 12345, "mime": "audio/mpeg", "published_date": "2026-12-06",
 "status": "published", "created_at": "...", "updated_at": "..."}
```

### GET /api/v1/audio/{id} — one audio (published only, else 404)
Same item shape.

### GET /api/v1/videos — list videos (published only)
Query: `?q=&page=&per_page=`. `q` matches title / description.
Item:
```json
{"id": 1, "title": "...", "description": "...", "duration_seconds": 600,
 "file_path": "uploads/video/<file>.mp4", "stream_url": "https://...",
 "thumbnail_path": "uploads/cover/<file>.jpg", "file_size": 12345,
 "mime": "video/mp4", "published_date": "2026-12-06", "status": "published",
 "created_at": "...", "updated_at": "..."}
```
Either `file_path` (uploaded) or `stream_url` (external) may be set.

### GET /api/v1/videos/{id} — one video (published only, else 404)

### GET /api/v1/books — list books (published only)
Query: `?q=&page=&per_page=`. `q` matches title / description / author / intro.
Item:
```json
{"id": 1, "title": "...", "description": "...", "author": "...",
 "intro": "...", "cover_path": "uploads/cover/<file>.jpg",
 "published_info": "...", "status": "published",
 "volumes": [{"id": 1, "book_id": 1, "volume_no": 1, "title": "Vol 1",
              "file_path": "uploads/book_pdf/<file>.pdf", "pages": 120,
              "file_size": 12345, "mime": "application/pdf",
              "created_at": "...", "updated_at": "..."}],
 "created_at": "...", "updated_at": "..."}
```

### GET /api/v1/books/{id} — one book with volumes (published only, else 404)

### GET /api/v1/books/{id}/volumes — volumes of a published book
Paginated envelope of volume items (same shape as inside a book).

### GET /api/v1/articles — list articles (published only)
Query: `?q=&category=&source=&page=&per_page=`.
`q` matches title / description / body / category / source.
Item:
```json
{"id": 1, "title": "...", "description": "...", "body": "...",
 "source": "Monthly", "issue_no": "12", "page_no": "5", "category": "Seerat",
 "pdf_path": "uploads/article_pdf/<file>.pdf", "allow_download": true,
 "status": "published", "created_at": "...", "updated_at": "..."}
```

### GET /api/v1/articles/{id} — one article (published only, else 404)

### GET /api/v1/testimonials — list testimonials (published AND approved only)
Query: `?q=&page=&per_page=`. `q` matches person_name / designation / text.
Item:
```json
{"id": 1, "person_name": "...", "designation": "...",
 "photo_path": "uploads/testimonial_photo/<file>.jpg", "text": "...",
 "title": "...", "description": "...", "approved": true,
 "status": "published", "created_at": "...", "updated_at": "..."}
```

### GET /api/v1/testimonials/{id} — one testimonial (published + approved, else 404)

### POST /api/v1/testimonials/submit — submit a testimonial (public, no auth)
Request:
```json
{"name": "Visitor Name", "designation": "Student", "text": "…"}
```
`name` is required (max 200 chars); `designation` is optional (max 200);
`text` is required (10–2000 chars). Field names match the public form on
`pages/tassurat.html`. Missing/invalid fields → `422`.
Response `201` (only the new id and a confirmation message — no internal
fields):
```json
{"id": 7, "message": "Thank you — your testimonial has been received and will appear after admin approval."}
```
The submission is stored with `status = "draft"` (the codebase default for
pending content) and `approved = false`, so it does **not** appear in the
public `GET /api/v1/testimonials` list or detail until an admin approves it
(`POST /api/v1/testimonials/{id}/approve`, which sets `approved = true`
and `status = "published"`).

### GET /api/v1/biography — list biography chapters (published only)
Ordered by `sort_order`, then `chapter_no`. Query: `?q=&page=&per_page=`.
Item:
```json
{"id": 1, "chapter_no": 1, "title": "...", "body": "...",
 "photo_path": "uploads/biography_photo/<file>.jpg",
 "sort_order": 1, "description": "...", "status": "published",
 "created_at": "...", "updated_at": "..."}
```

### GET /api/v1/biography/{id} — one chapter (published only, else 404)

### GET /api/v1/biography/attachments/list — list attachments (published only)
Paginated envelope of:
```json
{"id": 1, "title": "...", "description": "...",
 "file_path": "uploads/biography_pdf/<file>.pdf", "file_size": 12345,
 "mime": "application/pdf", "status": "published",
 "created_at": "...", "updated_at": "..."}
```

### GET /api/v1/biography/attachments/{id} — one attachment (published only, else 404)

### GET /api/v1/search?q= — grouped search (published only)
`q` is required (min length 1, else `422`). `?limit=` per group
(default `10`, max `50`). Response:
```json
{"audio": {"items": [ ... ], "total": 2},
 "videos": {"items": [ ... ], "total": 0},
 "books": {"items": [ ... ], "total": 1},
 "articles": {"items": [ ... ], "total": 0},
 "testimonials": {"items": [ ... ], "total": 0},
 "biography": {"items": [ ... ], "total": 0}}
```
Each group searches its own fields (title/description/body/text/topic/author
as applicable); testimonials additionally require `approved = true`.

### GET /api/v1/stats/public — published counts
```json
{"audio": 0, "videos": 0, "books": 0, "articles": 0, "testimonials": 0,
 "biography_chapters": 0, "biography_attachments": 0}
```

### GET /media/{type}/{filename} — serve an uploaded file
No auth. `type` is one of the upload types below. Supports HTTP Range:
`Range: bytes=0-99` → `206 Partial Content` with
`Content-Range: bytes 0-99/<size>` and `Accept-Ranges: bytes`.
Unknown type / missing file → `404`; invalid filename → `400`.

## Uploads (editor role)

### POST /api/v1/uploads
Multipart form: `file` (the file) + `type` (form field). `type` must be one of:

| type | extensions | MIME | max size |
|---|---|---|---|
| `audio` | .mp3 .m4a .wav .ogg .aac | audio/* | 50 MB |
| `video` | .mp4 .webm .mov .mkv | video/* | 500 MB |
| `book_pdf` | .pdf | application/pdf | 100 MB |
| `cover` | .jpg .jpeg .png .webp | image/jpeg, image/png, image/webp | 10 MB |
| `article_pdf` | .pdf | application/pdf | 100 MB |
| `testimonial_photo` | .jpg .jpeg .png .webp | image/* (jpeg/png/webp) | 10 MB |
| `biography_photo` | .jpg .jpeg .png .webp | image/* (jpeg/png/webp) | 10 MB |
| `biography_pdf` | .pdf | application/pdf | 100 MB |

Response `201`:
```json
{"type": "audio", "file_path": "uploads/audio/<uuid>.mp3",
 "filename": "<uuid>.mp3", "file_size": 12345, "mime": "audio/mpeg",
 "duration_seconds": 42, "url": "/media/audio/<uuid>.mp3"}
```
`duration_seconds` is filled by ffprobe for audio/video uploads when the
file is a readable media file, otherwise `null`. Wrong extension/MIME/
unknown type → `400`; over the size cap → `413`; no token → `401`;
role `user` → `403`. Files are stored on disk under
`backend/uploads/<type>/` with a generated UUID filename — never in the DB
(only `file_path` is stored on the content row; set it from the response).
Every single upload is also registered in the file manager
(`uploaded_files`, section mapped from the upload type) as an unused file.

### GET /api/v1/uploads/types
Bearer + editor. Returns the table above as JSON
(`{type: {extensions, max_bytes, max_mb}}`).

### GET /media/files/{section}/{subpath} — serve a bulk-uploaded file
No auth. `section` is one of the six bulk sections; `subpath` is the
preserved `original_path` (e.g. `Vol-1/book.pdf`). HTTP Range supported
(`206`). Unknown section / missing file → `404`.

## Admin endpoints (Bearer + role editor or admin)

Roles: `admin` and `editor`. All content CRUD, uploads, the file manager,
stats, the activity log and biography reorder accept either role
(`require_editor`). **User management is admin-only.** An editor may delete
draft/review/archived content but **may not delete published content**
(`403`); only an admin can delete published items (content rows and files
linked to them).

### GET /api/v1/admin/stats — dashboard counts
```json
{"audio": {"total": 0, "published": 0, "draft": 0, "review": 0, "archived": 0},
 "videos": {...}, "books": {...}, "articles": {...}, "testimonials": {...},
 "biography_chapters": {...}, "biography_attachments": {...},
 "uploaded_files": {"total": 0, "published": 0, "draft": 0, "review": 0, "archived": 0},
 "testimonials_pending": 0, "users": 1}
```
`testimonials_pending` = testimonials with `approved = false`.
`uploaded_files` counts every file registered by single and bulk uploads.

### Admin lists — GET /api/v1/admin/{section}
Sections: `audio`, `videos`, `books`, `articles`, `testimonials`,
`biography`, `biography-attachments`. Query: `?status=&q=&page=&per_page=`
(articles also accept `?category=` and `?source=`). **Unlike public lists,
admin lists return ALL statuses**; `?status=draft` filters to drafts.
Response: pagination envelope of the section's item shape.

### Admin single GET — GET /api/v1/admin/{section}/{id}
Returns the item in any status (drafts included). `404` if missing.

### Admin create — POST /api/v1/admin/{section} → 201
Body = the section's item fields (see public shapes; `status` defaults to
`draft` if omitted). `title` is required (plus `text` + `person_name` for
testimonials, `chapter_no` for biography chapters, `volume_no` + `title`
for volumes). Missing/invalid fields → `422`.

### Admin update — PUT /api/v1/admin/{section}/{id} → 200
Partial body; only supplied fields change. `404` if missing.

### Admin delete — DELETE /api/v1/admin/{section}/{id} → 204 (no body)
`404` if missing. Deleting a book also deletes its volumes. An editor
deleting a **published** item gets `403` (admin only); editors may delete
draft/review/archived items.

### Book volumes (editor role)
- `GET /api/v1/admin/books/{book_id}/volumes` — paginated envelope
- `POST /api/v1/admin/books/{book_id}/volumes` → `201`
  Body: `{"volume_no": 1, "title": "Vol 1", "file_path": "...", "pages": 120, "file_size": 12345, "mime": "application/pdf"}`.
  Duplicate `volume_no` for the same book → `409`. Missing book → `404`.
- `PUT /api/v1/admin/volumes/{volume_id}` → `200` (partial)
- `DELETE /api/v1/admin/volumes/{volume_id}` → `204`

### Testimonial moderation (editor role)
- `POST /api/v1/admin/testimonials/{id}/approve` → `200`
  Sets `approved = true`, `status = "published"` (becomes publicly visible).
- `POST /api/v1/admin/testimonials/{id}/reject` → `200`
  Sets `approved = false`, `status = "archived"`.
- Both are also available at `POST /api/v1/testimonials/{id}/approve|reject`
  (same behaviour, editor role).

### Admin writes on the public resource paths
For clients that prefer one path per resource, create/update/delete are
also exposed directly on the section paths, editor role:
`POST /api/v1/audio`, `PUT /api/v1/audio/{id}`, `DELETE /api/v1/audio/{id}`
(and the same for `videos`, `books`, `articles`, `testimonials`,
`biography`, `biography/attachments`). Behaviour is identical to the
`/api/v1/admin/...` equivalents.

### Duration extraction
When an audio/video item is created or its `file_path` is changed (admin
create/update, single upload, bulk upload), `duration_seconds` is filled
from the stored file with `ffprobe` if it was not provided. If ffprobe
fails or the file is not readable media, the value stays `null` (fail
soft — the request still succeeds).

## Roles & user management (admin only)

- `GET /api/v1/admin/users` → `200`: list of `{id, username, role,
  created_at}`.
- `POST /api/v1/admin/users` → `201`: body `{"username", "password"
  (min 8 chars), "role": "admin" | "editor"}`. Any other role → `400`;
  duplicate username → `409`.
- `PUT /api/v1/admin/users/{id}` → `200`: body `{"role"?,
  "password"?}` (min 8 chars). Invalid role → `400`.
- `DELETE /api/v1/admin/users/{id}` → `204`: cannot delete your own
  account (`400`) and cannot delete the last admin (`400`).
- All four return `403` for editors and `401` without a token. Passwords
  are bcrypt-hashed and never appear in responses or the activity log.

## Bulk upload (editor role)

### POST /api/v1/admin/uploads/bulk → 201
Multipart form: `section` (required, one of `biography`, `audio`,
`video`, `books`, `articles`, `testimonials`), `files` (one or more
files, same field name), `original_paths` (optional, repeated form field
aligned with `files` — the subfolder path to preserve, e.g.
`Vol-1/book.pdf`; defaults to the uploaded filename).

Accepted types per section (same validators as single uploads):

| section | accepted files |
|---|---|
| `audio` | .mp3 .m4a .wav .ogg .aac (audio/*, 50 MB) |
| `video` | .mp4 .webm .mov .mkv (video/*, 500 MB) |
| `books` | .pdf (100 MB) |
| `articles` | .pdf (100 MB) |
| `biography` | .pdf (100 MB) or .jpg/.jpeg/.png/.webp (10 MB) |
| `testimonials` | .jpg/.jpeg/.png/.webp (10 MB) |

Each file is validated, SHA-256 hashed and stored under
`backend/uploads/<section>/<original_path>` (subfolders preserved). A
file whose SHA-256 already exists in the same section is a **duplicate**:
no second copy is stored and the existing `file_id` is returned. For every
stored file (except `testimonials`) a **Draft** content item is
auto-created and linked: audio → `AudioItem`, video → `VideoItem`, books →
`Book` + `BookVolume` (`volume_no = 1`), articles → `Article`,
biography → `BiographyAttachment`. The draft title is the filename
without extension. `testimonials` stores the file only (no content item).
Audio/video drafts get `duration_seconds` from ffprobe when possible.
Nothing is published by a bulk upload. One `upload` activity entry is
logged per batch.

Response `201`:
```json
{"section": "books",
 "results": [{"filename": "kitab.pdf", "original_path": "Vol-1/kitab.pdf",
   "status": "stored", "file_id": 12, "content_id": 5,
   "content_type": "book",
   "sha256": "ab12...", "size": 12345, "message": null}],
 "stored": 1, "duplicates": 0, "errors": 0}
```
Per-file `status` is `stored` | `duplicate` | `error` (invalid files do
not abort the batch; `message` explains the failure). Unknown section →
`400`; no token → `401`; role `user` → `403`.

## File manager (editor role)

### GET /api/v1/admin/files
Query: `?section=` (one of the six sections), `?type=` (MIME prefix such
as `audio/` or `application/pdf`, or a bare extension such as `pdf`),
`?search=` (filename substring), `?sort=created_at_desc|created_at_asc`
(default `created_at_desc`), `?page=&per_page=` (pagination envelope).
Each item is an `UploadedFile` plus `linked_title`, `linked_status` and
`unused` (`true` when `linked_id` is null).

```json
{"items": [{"id": 12, "filename": "kitab.pdf",
  "original_path": "Vol-1/kitab.pdf", "section": "books",
  "mime": "application/pdf", "size_bytes": 12345, "sha256": "ab12...",
  "status": "draft", "linked_type": "book", "linked_id": 5,
  "uploaded_by": "admin", "created_at": "...", "updated_at": "...",
  "linked_title": "kitab", "linked_status": "draft", "unused": false}],
 "total": 1, "page": 1, "per_page": 20, "pages": 1}
```

### GET /api/v1/admin/files/{id}
One file with the same enriched fields. `404` if missing.

### DELETE /api/v1/admin/files/{id}
Always removes the disk file and the row. Rules:
- Unused file → deleted outright.
- Linked to a draft/review/archived item → deleted and the item's file
  path is cleared (unlinked).
- Linked to a **published** item → `409` naming the item's title/type,
  unless `?force=true`.
- `?force=true` on a published link → deletes the file and clears the
  item's file path, but only for admins; an editor gets `403`.

Response `200`: `{"detail": "File deleted", "id": 12}`.

### POST /api/v1/admin/files/{id}/replace
Multipart form: `file` (the replacement). Validated against the same
section/type rules as the original; SHA-256/size recomputed. Keeps the
same row id and linked content, updates the stored file (old disk file
removed) and the linked item's file path (audio/video durations are
re-probed). Replacing with content already stored under another file in
the same section → `409`. `404` if the file is missing.

## Activity log (editor role)

### GET /api/v1/admin/activity
Newest first, paginated (`?page=&per_page=`). Each entry:
`{id, user_id, username, action, entity_type, entity_id, detail,
created_at}`. `action` is one of `create`, `update`, `delete`, `publish`,
`status_change`, `approve`, `reject`, `upload`, `replace`, `reorder`.
Logged automatically from: admin CRUD (create/update/delete, publish and
status changes), testimonial approve/reject, single + bulk uploads,
file delete/replace, user management, biography reorder. Passwords are
never logged.

## Biography reorder (editor role)

### POST /api/v1/admin/biography/reorder → 200
Body: `{"chapter_ids": [3, 1, 2]}` — sets `sort_order` 0..n in the given
order. Unknown chapter id → `404`. The public `GET /api/v1/biography`
list is ordered by `sort_order` (then `chapter_no`).

```json
{"updated": 3, "chapter_ids": [3, 1, 2]}
```

## Field reference (create/update bodies)

- **audio:** `title*`, `description`, `topic`, `duration_seconds`,
  `file_path`, `file_size`, `mime`, `published_date` (YYYY-MM-DD), `status`
- **video:** `title*`, `description`, `duration_seconds`, `file_path`,
  `stream_url`, `thumbnail_path`, `file_size`, `mime`, `published_date`, `status`
- **book:** `title*`, `description`, `author`, `intro`, `cover_path`,
  `published_info`, `status`
- **article:** `title*`, `description`, `body`, `source`, `issue_no`,
  `page_no`, `category`, `pdf_path`, `allow_download` (default `true`), `status`
- **testimonial:** `person_name*`, `text*`, `designation`, `photo_path`,
  `title`, `description`, `approved` (default `false`), `status`
- **biography chapter:** `chapter_no*`, `title*`, `body`, `photo_path`
  (path from a `biography_photo` upload, e.g.
  `uploads/biography_photo/<file>.jpg`), `sort_order`
  (default `0`), `description`, `status`
- **biography attachment:** `title*`, `description`, `file_path`,
  `file_size`, `mime`, `status`

`*` = required on create. On update every field is optional.
