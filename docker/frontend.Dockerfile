FROM node:20.18.1-bookworm-slim AS build
WORKDIR /repo
COPY package.json ./
COPY frontend-client/package.json ./frontend-client/package.json
COPY frontend-admin/package.json ./frontend-admin/package.json
COPY packages/design-tokens/package.json ./packages/design-tokens/package.json
COPY packages/design-tokens/tailwind-preset.cjs ./packages/design-tokens/tailwind-preset.cjs
COPY packages/design-tokens/tailwind-preset.d.cts ./packages/design-tokens/tailwind-preset.d.cts
COPY packages/design-tokens/src ./packages/design-tokens/src
COPY frontend-client ./frontend-client
COPY frontend-admin ./frontend-admin
RUN if [ -f package-lock.json ]; then npm ci --no-audit --no-fund; else npm install --no-audit --no-fund; fi
ARG VITE_PUBLIC_WEB_URL
ARG VITE_SALON_PHONE
ARG VITE_SALON_ADDRESS
ARG VITE_SALON_MAP_URL
ARG VITE_SALON_HOURS
ENV VITE_PUBLIC_WEB_URL=${VITE_PUBLIC_WEB_URL} \
    VITE_SALON_PHONE=${VITE_SALON_PHONE} \
    VITE_SALON_ADDRESS=${VITE_SALON_ADDRESS} \
    VITE_SALON_MAP_URL=${VITE_SALON_MAP_URL} \
    VITE_SALON_HOURS=${VITE_SALON_HOURS}
RUN npm run build:client && npm run build:admin

FROM nginx:1.27.3-alpine
RUN mkdir -p /etc/nginx/snippets
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY docker/aquaspa-security-headers.conf /etc/nginx/snippets/aquaspa-security-headers.conf
COPY --from=build /repo/frontend-client/dist /usr/share/nginx/html/
COPY --from=build /repo/frontend-admin/dist /usr/share/nginx/html/admin/
RUN mkdir -p /data/media && chown -R nginx:nginx /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 CMD wget -q -O /dev/null http://127.0.0.1/healthz || exit 1
