# Build context: repository root (tests import contracts/taxonomy.json).
#   docker build -f web/Dockerfile -t zerohop/web .
FROM node:20-alpine AS build
WORKDIR /src
COPY contracts ./contracts
COPY web/package.json web/package-lock.json ./web/
WORKDIR /src/web
RUN npm ci --no-audit --no-fund
COPY web ./
RUN npm run build

# Unprivileged nginx (uid 101, listens on 8080) serves the SPA and proxies /api to triage-service.
FROM nginxinc/nginx-unprivileged:1.27-alpine
COPY web/nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /src/web/dist /usr/share/nginx/html
ENV API_UPSTREAM=triage-service:8080 \
    DNS_RESOLVER=127.0.0.11
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s CMD wget -q -O /dev/null http://127.0.0.1:8080/healthz || exit 1
