"""Maktabah Al-Irshad API — FastAPI entrypoint.

Base URL (dev): http://127.0.0.1:8000
API base:       http://127.0.0.1:8000/api/v1
Swagger docs:   http://127.0.0.1:8000/docs
Media:          http://127.0.0.1:8000/media/<type>/<filename> (Range supported)

Media files live on the configured storage backend (local disk by
default, Cloudflare R2 when STORAGE_BACKEND=r2 — see app/storage.py).
The logical paths in the database never change; only the backend does.
"""
import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from .config import settings
from .database import engine
from .routers import admin, auth_routes, files, public, uploads_routes
from .storage import get_storage, logical_to_key, storage_range_response
from .uploads import SECTIONS, validate_media_name

@asynccontextmanager
async def lifespan(_app):
    # Fail loudly at startup when STORAGE_BACKEND=r2 is misconfigured
    # (missing R2 env vars) instead of failing on the first upload.
    get_storage()
    yield


app = FastAPI(
    title="Maktabah Al-Irshad API",
    description="Backend for the Maktabah Al-Irshad app (MEEM ONLINE ACADEMY).",
    version="1.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(public.router)
app.include_router(auth_routes.router)
app.include_router(admin.router)
app.include_router(uploads_routes.router)
app.include_router(files.router)

# Admin Panel (static): ~/workspace/maktabah-al-irshad/admin/
# Served at http://127.0.0.1:8000/admin/ (admin.html via html=True).
ADMIN_DIR = Path(__file__).resolve().parents[2] / "admin"
if ADMIN_DIR.is_dir():
    # StaticFiles(html=True) only serves index.html at the directory root,
    # so redirect /admin/ to the panel entry file (registered before the
    # mount so it wins the route match).
    @app.get("/admin/", include_in_schema=False)
    def admin_index():
        from fastapi.responses import RedirectResponse

        return RedirectResponse("/admin/admin.html", status_code=302)

    app.mount("/admin", StaticFiles(directory=str(ADMIN_DIR), html=True), name="admin")


@app.get("/health")
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception as exc:  # noqa: BLE001
        db_status = f"error: {exc}"
    return {"status": "ok", "db": db_status}


@app.get("/media/{upload_type}/{filename}")
def serve_media(upload_type: str, filename: str, request: Request):
    """Serve an uploaded file with HTTP Range support (206 Partial Content).
    Served from the configured storage backend (local disk or R2)."""
    key = validate_media_name(upload_type, filename)
    return _serve_logical(f"uploads/{key}", request)


@app.get("/media/files/{section}/{subpath:path}")
def serve_bulk_media(section: str, subpath: str, request: Request):
    """Serve a bulk-uploaded file (stored under uploads/<section>/ with
    preserved subfolders), with HTTP Range support. Served from the
    configured storage backend (local disk or R2)."""
    if section not in SECTIONS:
        raise HTTPException(status_code=404, detail="Unknown section")
    if not subpath or subpath.startswith("/") or ".." in subpath.split("/"):
        raise HTTPException(status_code=400, detail="Invalid path")
    return _serve_logical(f"uploads/{section}/{subpath}", request)


def _serve_logical(logical_path: str, request: Request):
    """Resolve a logical DB path ('uploads/...') on the storage backend
    and stream it with Range support."""
    storage = get_storage()
    obj = storage.head(logical_to_key(logical_path))
    if obj is None:
        raise HTTPException(status_code=404, detail="File not found")
    media_type = (
        obj.content_type
        or mimetypes.guess_type(logical_path)[0]
        or "application/octet-stream"
    )
    return storage_range_response(
        storage, obj.key, obj.size, media_type,
        request.headers.get("range"),
    )
