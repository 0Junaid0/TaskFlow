# Architecture — TaskFlow

## 1. Architectural Style
TaskFlow uses a **Modular Monolith** backend architecture with **Service-Layer Separation** and a decoupled **Single-Page Application (SPA)** frontend.

## 2. Backend Architecture (Django)
The backend is organized into 9 domain-driven Django apps under `backend/apps/`:

| App | Responsibility |
| :--- | :--- |
| `accounts` | Custom User model, JWT auth, email verification, password reset, user profiles |
| `workspaces` | Tenant boundaries, workspace CRUD, memberships, invitations, RBAC |
| `projects` | Project CRUD, project membership, status lifecycle, progress calculation |
| `tasks` | Tasks, subtasks, assignees, labels, dependencies, time entries, bulk ops |
| `collaboration` | Task comments, user mentions, file attachments, WebSocket consumers |
| `notifications` | In-app notifications, email dispatch, notification preferences |
| `analytics` | Aggregated DB queries for dashboards, workload, and progress |
| `ai_assistant` | Provider-agnostic AI service, rate limiting, generation history |
| `audit` | Immutable security and activity audit trail |

### Layering Rules
- **Models**: Schema, constraints, indexes, UUID primary keys. No complex cross-app orchestration.
- **Selectors**: Read-only query functions (`selectors.py`) with `select_related` / `prefetch_related` optimization and tenant scoping.
- **Services**: Transactional business logic (`services.py`) using `@transaction.atomic`.
- **Permissions**: DRF permission classes (`permissions.py`) enforcing workspace & project RBAC.
- **Serializers**: Input validation and output representation only.
- **Views**: Thin HTTP adapters calling selectors/services and returning standardized responses.
- **Tasks**: Celery tasks (`tasks.py`) for async emails, reminders, notifications, and AI jobs.

## 3. Multi-Tenancy & Tenant Isolation
- Every workspace-owned entity is scoped directly or transitively to a `Workspace`.
- Workspace context is resolved from authenticated URL/resource ownership and verified against `WorkspaceMember` — never trusted blindly from client-supplied headers or body fields.
- All selectors require `user` and `workspace` (or `project` verified against `workspace`) so cross-tenant data leakage is prevented by construction.

## 4. Real-Time & Async Infrastructure
- **Redis**: Channels layer, cache backend, Celery broker & result backend.
- **Django Channels (ASGI)**: Authenticated WebSocket connections (`ws/workspaces/<id>/`, `ws/projects/<id>/`, `ws/notifications/`) validated against workspace/project permissions.
- **Celery Worker & Beat**: Asynchronous email delivery, due-date reminder scheduling, and heavy background tasks.

## 5. Frontend Architecture (React + TypeScript)
- **Server State**: TanStack Query (`@tanstack/react-query`) for caching, invalidation, optimistic updates.
- **Client State**: Zustand for UI state (active workspace selection, sidebar collapse, theme).
- **Forms**: React Hook Form + Zod schemas.
- **HTTP Client**: Centralized Axios instance with JWT interceptor and automatic refresh token rotation.
- **UI**: Tailwind CSS + shadcn/ui components, `dnd-kit` for Kanban drag-and-drop, `Recharts` for analytics.
