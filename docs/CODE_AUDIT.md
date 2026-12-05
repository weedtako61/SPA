# AQUASPA — code audit and remediation report

**Audit date:** 2026-12-05  
**Repository:** [weedtako61/SPA](https://github.com/weedtako61/SPA)  
**Branch:** `main`  
**Verified commit:** `1f95144390393cb34b3bde6723d26e7be6994939`  
**CI:** [AQUASPA checks — successful full run](https://github.com/weedtako61/SPA/actions/runs/47495543428)

## Scope and method

The repository inventory contained **121 tracked files** across backend, public client, admin client, design tokens, scripts, Docker configuration, migrations, tests, documentation and CI.

The review concentrated on end-to-end and high-risk paths:

- administrator authentication, cookie sessions, CSRF and Origin validation;
- admin API authorization, CMS CRUD, database constraint handling and audit events;
- public catalogue, availability, booking creation/cancellation and waitlist;
- personal-data consent and phone-number normalization;
- money representation, salon currency and timezone handling;
- media upload, database associations and persistent storage;
- local development routing, production Nginx routing and container configuration;
- CI dependency installation, static analysis, Linux/Windows migrations and builds.

This report does **not** claim that a human manually certified every character in all 121 files. It records the concrete code-path review, automated static checks, tests, builds and fixes completed. Automated checks cannot replace a manual browser review, penetration test or production operations rehearsal.

## Defects found and changes made

### 1. Local admin URL and startup

**Problem:** the admin app ran on a separate Vite port. A browser pointed at the public port could get connection refused or reach the public app without reaching the Vue admin.

**Fix:**

- `npm run dev:client` now starts both Vite processes through `scripts/dev-stack.mjs`.
- The React Vite server proxies `/admin` to the Vue Vite server and proxies its HMR WebSocket.
- The Vue app keeps `base: "/admin/"`.
- Admin brand navigation no longer uses a placeholder `href="#"`.
- Local setup docs now consistently use **http://localhost:5173/admin/**.
- Added `scripts/smoke-dev-stack.mjs`: it starts both servers and makes real HTTP requests to the public route, admin route and Vue entry module through port 5173.

**Verified:** GitHub Actions reports: “Local dev smoke test passed: / and /admin/ both work on port 5173.”

### 2. Admin CSRF / Origin validation

**Problem:** the login request could be rejected with “Источник запроса не разрешён” even though the public origin was configured. Loopback aliases such as `localhost` and `127.0.0.1` are distinct browser origins.

**Fix:**

- The backend builds a normalized allowlist from `CORS_ORIGINS` and `PUBLIC_WEB_URL`.
- In development/test only, loopback aliases are accepted on the same scheme and port.
- Production remains exact-origin allowlist matching.
- Double-submit CSRF cookie/header validation remains enabled; the protection was not disabled.
- Rejected Origin values are logged for diagnosis without logging passwords or tokens.

### 3. Admin password recovery

**Problem:** CLI supported only `seed` and `create-admin`; it had no password reset option.

**Fix:** `python -m app.cli reset-admin-password` now securely resets an existing account using Argon2, verifies the password twice and revokes active sessions. It preserves the admin identity and application data.

### 4. Country-specific phone numbers

**Problem:** guest phone numbers were parsed with a hardcoded Russian default region, despite the production example being configured for Vietnam.

**Fix:**

- Added `PHONE_DEFAULT_REGION` with validation against supported phone regions.
- Booking and waitlist validation use the configured region.
- The production example sets `PHONE_DEFAULT_REGION=VN`.
- Docker Compose now passes the variable into the API container.
- Added tests for a Vietnamese national-format number normalizing to E.164.
- Removed Russian-only phone placeholders from the booking/waitlist UI.

### 5. Waitlist privacy consent

**Problem:** the public waitlist captured contact details but did not require and persist a separate personal-data consent.

**Fix:**

- Waitlist form now requires an explicit consent checkbox and links to the privacy policy.
- Backend rejects requests without consent.
- Consent timestamp and policy version are saved.
- Admin waitlist records expose the consent fields.
- Migration `0004_waitlist_consent` adds columns without deleting existing waitlist rows. Existing rows are not falsely marked as consented.

### 6. Currency and timezone correctness

**Problem:** UI used a fixed 100-unit scale for prices, which is not correct for currencies such as VND that have no fractional minor unit. Admin timestamps also used the browser timezone.

**Fix:**

- Public client and admin derive currency precision from `Intl.NumberFormat`.
- RUB retains 2 fractional digits; VND uses 0.
- Admin forms use the correct input step and scaling for service/add-on prices.
- Admin timestamps display in the salon's configured IANA timezone.
- Removed RUB-specific price text from public business structured data.

### 7. CMS service/media association

**Problem:** media IDs are association data, not direct `Service` ORM columns. The update path now excludes `media_ids` from direct ORM field assignment and updates the join table separately.

### 8. Database constraint failures

**Problem:** duplicate unique values (for example, category/service slugs) could otherwise surface as an unhelpful internal server error.

**Fix:** SQLAlchemy integrity conflicts now return a stable `409 resource_conflict` response. A duplicate service slug integration test verifies the contract. Unexpected server errors log a server-side traceback while keeping the public response generic.

### 9. Dependency and container maintenance

- Node runtime standardized on Node 24; `.nvmrc` added.
- Vite updated from 6.0.1 to 6.4.6 in both frontend workspaces.
- npm lockfile regenerated and synchronized; frontend Docker build now copies the lockfile and uses `npm ci`.
- GitHub Actions updated to Node-24-capable action releases.
- API Docker image updated to Python 3.12.16.
- Web Docker image updated to Nginx 1.30.8.
- Docker Compose passes the salon phone region to the API container.
- CI permissions are read-only by default; lockfile-writing jobs receive write permission only where needed.
- Workflow concurrency and rebase-before-push prevent independent lockfile jobs racing to update `main`.

## Automated verification

Verified on commit `1f95144390393cb34b3bde6723d26e7be6994939`:

| Check | Result |
|---|---:|
| Backend static analysis (`ruff check app tests`) | Passed |
| Backend tests, Python 3.12 | 32 passed |
| Alembic migrations, Windows / Python 3.13 | Passed |
| Backend tests, Windows / Python 3.13 | 32 passed |
| Public client TypeScript + Vite build | Passed |
| Vue admin TypeScript + Vite build | Passed |
| Public client tests | 7 passed |
| Local single-origin dev HTTP smoke test | Passed |
| Docker Compose validation | Passed |
| API Docker image build | Passed |
| Web/Nginx Docker image build | Passed |

No real deployment to an external server was performed.

## Remaining work before public production

These are known operational/product limitations, not claims that CI has verified them:

1. **Real SMS:** SMS-like notifications currently use the development console transport. Connect a real SMS provider and test delivery, retries, rate limits and opt-out handling before using this for real guests.
2. **Media security pipeline:** uploads have server-side type/signature and size checks, but there is no antivirus scanning or full image re-encoding/video transcoding pipeline. Add those controls before accepting arbitrary public uploads at scale.
3. **Backups and recovery:** run and document a database + media backup/restore drill. Keep backups outside the application host.
4. **Monitoring and operations:** add production error monitoring, uptime checks, disk-space alerts, log retention and a release rollback procedure.
5. **Security review:** run an external dependency/container scan and a penetration test against a deployed HTTPS staging environment; manually test session lifecycle, role boundaries, CSRF, upload limits and cancellation-token handling.
6. **Browser QA and performance:** manually test the full guest/admin journeys at desktop and mobile breakpoints. Measure Core Web Vitals on a real deployed build; no real-world LCP/INP/CLS measurements are claimed by this audit.
7. **Data/legal configuration:** confirm the actual data controller, policy wording, retention schedule, deletion process and operator jurisdiction before accepting real guest health/contact data.
8. **Scaling:** SQLite is configured for a single API instance. For multiple API replicas or higher write concurrency, plan migration to PostgreSQL and external object storage/queue infrastructure.
9. **Admin component modularity:** `frontend-admin/src/App.vue` is still a large single-file admin application. It builds and is covered by the current UI smoke check, but should be split into route views, data clients and reusable editors in a separately tested refactor.

Payments remain intentionally out of scope. Booking can be created and managed without a payment gateway or money being charged.

## Recommended local update

For the existing Windows checkout at `F:\SPA`:

```powershell
cd F:\SPA
git pull origin main
node -v
npm ci
```

Use Node 24 (or at least 22.12+). Restart the backend after the update so the new migration and configuration are loaded:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.lock
cd backend
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second PowerShell window:

```powershell
cd F:\SPA
npm run dev:client
```

This launches public site and admin together. Use **http://localhost:5173/admin/**; do not separately run `npm run dev:admin` in this workflow.
