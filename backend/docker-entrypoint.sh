#!/bin/sh
set -eu
cd /app
mkdir -p "${MEDIA_ROOT:-/data/media}"
alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips="*"
