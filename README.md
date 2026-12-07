# TaskFlow

**Plan smarter. Collaborate better. Deliver faster.**

TaskFlow is a production-oriented, multi-tenant project management SaaS built as a Django REST Framework modular monolith with a React + TypeScript single-page frontend.

> **Status:** All 10 phases complete (Auth, Multi-tenant Workspaces, Projects, Tasks, Kanban/List/Calendar/Timeline Views, Real-time Collaboration & Notifications, Analytics, Platform Admin & Personal Mode, AI Assistant, Security/IDOR Testing & Optimization). See [DEVELOPMENT_ROADMAP.md](./DEVELOPMENT_ROADMAP.md).

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| Backend | Python 3.12+, Django 5.1, Django REST Framework, SimpleJWT, drf-spectacular, Django Channels, Celery |
| Data | PostgreSQL 16, Redis 7 |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, shadcn/ui, React Router, TanStack Query, Zustand, React Hook Form, Zod, Axios, dnd-kit, Recharts |
| Infrastructure | Docker, Docker Compose, GitHub Actions, S3-compatible storage, Sentry |

## Repository Structure

```text
TaskFlow/
├── backend/
│   ├── config/              # Settings (base/dev/test/prod), URLs, ASGI/WSGI, Celery, exception handler
│   ├── apps/
│   │   ├── common/          # Shared base models, health check
│   │   ├── accounts/        # Custom user model, auth, profiles
│   │   ├── workspaces/      # Tenants, members, invitations, RBAC
│   │   ├── projects/        # Projects and project membership
│   │   ├── tasks/           # Tasks, subtasks, labels, dependencies, time tracking
│   │   ├── collaboration/   # Comments, mentions, attachments, WebSockets
│   │   ├── notifications/   # In-app and email notifications
│   │   ├── analytics/       # Dashboard metrics
│   │   ├── ai_assistant/    # Provider-agnostic AI features
│   │   └── audit/           # Audit trail
│   ├── requirements/        # base / dev / prod
│   └── Dockerfile
├── frontend/                # React + TypeScript + Vite SPA (nginx in production)
├── .github/workflows/       # CI pipeline
├── docker-compose.yml       # Local stack
└── docker-compose.prod.yml  # Production overrides
```

## Quick Start (Docker — recommended)

```bash
cp .env.example .env          # then edit secrets
docker compose up -d --build
```

| URL | Description |
| :--- | :--- |
| http://localhost:5173 | Frontend |
| http://localhost:8000/api/v1/health/ | Health check |
| http://localhost:8000/api/v1/docs/ | Swagger UI |
| http://localhost:8000/api/v1/redoc/ | ReDoc |

Migrations run automatically when the backend container starts.

## Local Development (without Docker)

Requires PostgreSQL and Redis reachable at the URLs in `.env` (you can run just those with `docker compose up -d postgres redis`).

### Backend
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements/dev.txt
python manage.py migrate
python manage.py runserver       # ASGI server via Daphne
```

### Frontend
```bash
cd frontend
npm install
npm run dev                      # http://localhost:5173
```

## Testing & Quality

```bash
# Backend
cd backend
ruff check .
python manage.py makemigrations --check --dry-run
pytest --cov

# Frontend
cd frontend
npm run lint
npm run test
npm run build
# Optional Playwright E2E (requires running backend + frontend)
npm run test:e2e
```

By default backend tests use an in-memory SQLite database for speed; set `TEST_DATABASE_URL` to run them against PostgreSQL (CI does this).

## Documentation

- [Product Requirements](./PRD.md)
- [Architecture](./ARCHITECTURE.md)
- [Database Design & ER Diagram](./DATABASE.md)
- [API Conventions](./API_DOCUMENTATION.md)
- [Security](./SECURITY.md)
- [Development Roadmap](./DEVELOPMENT_ROADMAP.md)
- [Deployment](./DEPLOYMENT.md)
- [Contributing](./CONTRIBUTING.md)
