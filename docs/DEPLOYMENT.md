# AQUASPA production deployment

## Architecture

- `api`: Python 3.12 + FastAPI, non-root user, SQLite database and uploaded media on the persistent `aquaspa_data` volume. Alembic migrations run before the API process starts.
- `web`: Nginx serves the prerendered React public site at `/` and the Vue administration SPA at `/admin/`. API requests are reverse-proxied to FastAPI. Public media is served directly from the shared read-only volume by Nginx with byte-range support.
- SQLite and media persist across container replacement. The API container filesystem is read-only except for its mounted data volume and temporary filesystem.

## Host requirements

Docker Engine with the Compose v2 plugin, a persistent disk for Docker volumes, and a TLS termination point. Put this stack behind a trusted HTTPS load balancer/reverse proxy, or configure TLS on the host proxy in front of the published HTTP port. Do not expose the HTTP listener directly to the public internet: production cookies are Secure and the public URL/CORS allowlist must be HTTPS.

## First deployment

1. Copy `.env.production.example` to `.env`.
2. Set `SECRET_KEY` to a cryptographically random value (at least 32 characters), and set `PUBLIC_ORIGIN` and `PUBLIC_WEB_URL` to the exact public HTTPS origin. Configure SMTP if transactional email is required.
3. Set salon-specific values (currency, IANA timezone, `PHONE_DEFAULT_REGION` such as `VN`, policy version, phone/address/hours) before building the frontend. The phone region is used to validate local subscriber numbers entered without an international `+` prefix.
4. Build and start:

   ```sh
   docker compose --env-file .env up -d --build
   docker compose ps
   docker compose logs -f api web
   ```

   The API entrypoint applies Alembic migrations before starting Uvicorn. The health check waits for the API before starting Nginx.
5. Seed catalog data once:

   ```sh
   docker compose exec api python -m app.cli seed
   ```

6. Create the first owner interactively:

   ```sh
   docker compose exec api python -m app.cli create-admin
   ```

   Use a unique password of at least 12 characters. No default administrator is created.
7. Verify `https://YOUR_HOST/healthz`, `https://YOUR_HOST/health`, the public site, and `https://YOUR_HOST/admin/`.

The Nginx container listens on port 80 internally. Compose publishes host port 8080 by default; change `HTTP_PORT` if needed. The HTTPS proxy must preserve the original host and set `X-Forwarded-Proto: https`.

## Operations

- Logs: `docker compose logs --tail=200 api web`.
- Restart: `docker compose restart api web`.
- Deploy updated code: `docker compose --env-file .env up -d --build`.
- Backup: stop API writes or use SQLite's online backup API before copying the database. At minimum, preserve `aquaspa_data/aquaspa.db` and the entire `aquaspa_data/media/` directory together. Keep encrypted off-host backups and test restoration.
- Restore: stop the stack, restore the database and media to the named volume, then start the stack.
- Create a database backup from the host with a controlled maintenance window: `docker compose stop api`, copy the volume using a temporary helper container, then `docker compose start api`. Do not copy only the main SQLite file while WAL writes are active.
- Remove containers without deleting data: `docker compose down`. **Never use `docker compose down -v` unless intentionally destroying all database and media data.**

## Security checklist

- HTTPS is terminated by a trusted proxy; port 8080 is firewalled from public access.
- `SECRET_KEY` is unique, random, private, and not committed.
- CORS is restricted to the single intended public origin; admin is same-origin under `/admin/`.
- Secure cookies remain enabled. Admin credentials are created interactively.
- Database and media use a persistent volume; media is mounted read-only in Nginx.
- Nginx disables server tokens, limits request bodies, applies CSP and browser security headers, avoids directory listing, serves fingerprinted assets with immutable caching, and supports media byte ranges.
- Admin and API responses are not cached by the browser; private booking detail remains protected by the API.
- Backups are encrypted, off-host, and restoration is periodically tested.
- Configure host firewall, SSH access, OS/Docker updates, log rotation, monitoring, and SMTP credentials outside source control.

## Limitations to account for

SQLite is suitable for a single API instance with modest write concurrency. Do not horizontally scale multiple API containers against this SQLite volume. For higher write throughput or multiple API replicas, migrate deliberately to PostgreSQL and revisit the SQLite-specific transaction and migration assumptions. The supplied Compose stack is a single-host deployment baseline, not a managed high-availability platform.
