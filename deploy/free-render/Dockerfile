# Maktabah Al-Irshad API — Render free web service (Docker).
# Build context is the project root (render.yaml sets dockerfilePath).
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
# ffprobe (for audio/video duration detection) — the duration probe fails
# soft without it, but durations are part of the audio/video UX.
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
    ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ ./backend/
COPY admin/ ./admin/
RUN mkdir -p /app/backend/uploads
WORKDIR /app/backend
# Render injects $PORT; uvicorn binds 0.0.0.0. setup.py is idempotent
# (migrations + first-time admin seed only), so it is safe on every boot.
CMD ["sh", "-c", "python setup.py && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
