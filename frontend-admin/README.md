# AQUASPA Admin

Vue 3 + TypeScript admin application. From repository root run `npm install`, copy `.env.example` to `.env` inside this folder and run `npm run dev:admin`. The app is served at http://localhost:5174 and proxies /api and /media to FastAPI at http://127.0.0.1:8000.

Build with `npm run build:admin`. Configure production web server to serve the SPA fallback and proxy /api and /media to the backend.

Security: access and refresh tokens remain HttpOnly cookies; no token is stored in localStorage. CSRF double-submit token is obtained before mutations, and login sends X-Login-Email. On protected API 401, one refresh attempt is made. API roles remain authoritative. Salon settings writes are shown only to owners; managers get read-only settings. Booking list PII is masked by backend; detail endpoint is shown only after authenticated access. Uploads use multipart form data and backend-side signature and size validation.
