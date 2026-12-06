# Deployment Guide — TaskFlow

## 1. Prerequisites
- Docker Engine 24+ with Docker Compose v2+
- A domain with TLS terminated at a reverse proxy / load balancer
- S3-compatible object storage for media (AWS S3, MinIO, Cloudflare R2, ...)
- Optional: Sentry DSN for error monitoring, SMTP credentials for email

## 2. Services

| Service | Image / Build | Purpose | Health check |
| :--- | :--- | :--- | :--- |
| `postgres` | `postgres:16-alpine` | Primary database | `pg_isready` |
| `redis` | `redis:7-alpine` | Cache, Channels layer, Celery broker/results | `redis-cli ping` |
| `backend` | `backend/Dockerfile` | Django ASGI app via Daphne (HTTP + WebSockets) | `GET /api/v1/health/` |
| `celery_worker` | `backend/Dockerfile` | Async jobs (email, notifications, AI) | — |
| `celery_beat` | `backend/Dockerfile` | Scheduled jobs (due-date reminders) | — |
| `frontend` | `frontend/Dockerfile` | Static SPA on nginx; proxies `/api` and `/ws` to backend | `GET /` |

## 3. Environment Configuration
Copy `.env.example` to `.env` and set at minimum:

| Variable | Production value |
| :--- | :--- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.prod` |
| `DJANGO_SECRET_KEY` | Long random string (≥ 32 chars). Prod settings refuse to start otherwise. |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_ALLOWED_HOSTS` | Your domain(s) |
| `POSTGRES_*` | Strong credentials |
| `CORS_ALLOWED_ORIGINS` / `FRONTEND_URL` | Your frontend origin |
| `USE_S3_STORAGE` + `AWS_*` | S3-compatible media storage |
| `SENTRY_DSN` | Optional |

Generate a secret key:
```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

## 4. Local Development Stack
```bash
cp .env.example .env
docker compose up -d --build
docker compose ps
curl http://localhost:8000/api/v1/health/
```
- Frontend (nginx build): http://localhost:5173
- API: http://localhost:8000/api/v1/ — Swagger UI at `/api/v1/docs/`
- Migrations run automatically when the `backend` container starts.

## 5. Production Deployment
```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```
The production override:
- Installs only production requirements and runs as a non-root user.
- Removes source bind mounts and closes public Postgres/Redis ports.
- Runs `migrate` and `collectstatic` on start; serves static files with WhiteNoise.
- Enables HSTS, secure cookies, SSL redirect and Sentry (if configured).

## 6. Migrations
```bash
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py createsuperuser
```

## 7. CI/CD
`.github/workflows/ci.yml` runs on every push / PR to `main`:
- **Backend**: ruff lint, migration drift check, pytest with coverage against PostgreSQL 16 + Redis 7 service containers.
- **Frontend**: ESLint, Vitest, TypeScript build.
- **Docker**: builds backend and frontend images to catch Dockerfile regressions.
