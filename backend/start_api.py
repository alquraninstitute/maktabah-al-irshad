"""Start the Maktabah Al-Irshad API.

Loads backend/.env via Python (NEVER source it in bash — values may contain
shell-special characters) and launches uvicorn on 127.0.0.1:8000.

Usage:  python3 start_api.py        (from backend/, or anywhere)
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# Load .env via Python.
env_path = HERE / ".env"
if env_path.exists():
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

os.chdir(HERE)
sys.argv = ["uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"]

from uvicorn import main as uv_main  # noqa: E402

if __name__ == "__main__":
    uv_main()
