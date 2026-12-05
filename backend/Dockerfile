FROM python:3.12.16-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app

WORKDIR /app

RUN groupadd --system aquaspa && useradd --system --gid aquaspa --home-dir /home/aquaspa aquaspa \
    && mkdir -p /data/media \
    && chown -R aquaspa:aquaspa /data

# requirements.lock pins the complete resolved Python environment, including transitive packages.
COPY backend/requirements.lock /app/requirements.lock
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /app/requirements.lock

COPY backend/alembic.ini /app/alembic.ini
COPY backend/alembic /app/alembic
COPY backend/app /app/app
COPY backend/docker-entrypoint.sh /app/docker-entrypoint.sh
RUN chmod 0755 /app/docker-entrypoint.sh && chown -R aquaspa:aquaspa /app

USER aquaspa
EXPOSE 8000
ENTRYPOINT ["/app/docker-entrypoint.sh"]
