"""Maktabah Al-Irshad API — FastAPI entrypoint.

Base URL (dev): http://127.0.0.1:8000
API base:       http://127.0.0.1:8000/api/v1
Swagger docs:   http://127.0.0.1:8000/docs
Media:          http://127.0.0.1:8000/media/<type>/<filename> (Range supported)
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from .config import settings
from .database import engine
from .routers import admin, auth_routes, files, public, uploads_routes
from .uploads import SECTIONS, RangeFileResponse, media_path

app = FastAPI(
    title="Maktabah Al-Irshad API",
    description="Backend for the Maktabah Al-Irshad app (MEEM ONLINE ACADEMY).",
    version="1.1.0",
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
def serve_media(upload_type: str, filename: str):
    """Serve an uploaded file with HTTP Range support (206 Partial Content)."""
    path = media_path(upload_type, filename)
    return RangeFileResponse(path)


@app.get("/media/files/{section}/{subpath:path}")
def serve_bulk_media(section: str, subpath: str):
    """Serve a bulk-uploaded file (stored under uploads/<section>/ with
    preserved subfolders), with HTTP Range support."""
    from fastapi import HTTPException

    if section not in SECTIONS:
        raise HTTPException(status_code=404, detail="Unknown section")
    root = (settings.UPLOAD_DIR / section).resolve()
    path = (root / subpath).resolve()
    if root not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return RangeFileResponse(path)
