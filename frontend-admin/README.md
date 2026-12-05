# AQUASPA Admin

Vue 3 + TypeScript administrative application. For local development, run it together with the public client from the repository root:

```powershell
npm ci
npm run dev:client
```

The local launcher starts the public React app on port 5173 and this Vue app on its internal port 5174. The client Vite server proxies `/admin/` and the admin HMR WebSocket, so open the admin at **http://localhost:5173/admin/**. Do not start `npm run dev:admin` separately in this workflow.

The admin app can be built independently with `npm run build:admin`. Production Nginx serves its build under `/admin/` and proxies `/api` and `/media` to FastAPI.

Security: access and refresh tokens remain HttpOnly cookies; no token is stored in localStorage. CSRF double-submit token is obtained before mutations, and login sends X-Login-Email. On protected API 401, one refresh attempt is made. API roles remain authoritative. Salon settings writes are shown only to owners; managers get read-only settings. Booking list PII is masked by backend; detail endpoint is shown only after authenticated access. Uploads use multipart form data and backend-side signature and size validation.
