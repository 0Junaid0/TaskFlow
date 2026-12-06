# API Documentation & Conventions — TaskFlow

## 1. Base URL & Versioning
All REST endpoints are served under:
```text
/api/v1/
```
OpenAPI 3.0 schema & interactive docs (via `drf-spectacular`):
- Schema: `/api/v1/schema/`
- Swagger UI: `/api/v1/docs/`
- ReDoc: `/api/v1/redoc/`

## 2. Module Endpoint Prefixes
- `/api/v1/auth/` — Registration, login, token refresh, logout, password reset, email verification, profile
- `/api/v1/workspaces/` — Workspace CRUD, switching, members, invitations, settings, activity
- `/api/v1/projects/` — Project CRUD, members, status updates, activity
- `/api/v1/tasks/` — Task CRUD, subtasks, assignees, labels, dependencies, time entries, bulk operations
- `/api/v1/collaboration/` — Comments, attachments, activity feeds
- `/api/v1/notifications/` — Notification list, mark read, mark all read, preferences
- `/api/v1/analytics/` — Dashboard KPIs, workload, status/priority distributions
- `/api/v1/ai/` — AI task generation, suggestions, summaries, reports, history
- `/api/v1/health/` — Liveness and readiness health check

## 3. Standard Response Envelope & Errors
- **Success**: Standard DRF JSON payloads (`200 OK`, `201 Created`, `204 No Content`).
- **Paginated List**:
  ```json
  {
    "count": 42,
    "next": "...",
    "previous": null,
    "results": []
  }
  ```
- **Error Response** (Centralized Exception Handler):
  ```json
  {
    "error": {
      "code": "validation_error",
      "message": "Invalid input.",
      "details": {}
    }
  }
  ```

## 4. Authentication & Headers
- `Authorization: Bearer <access_token>`
- Refresh tokens are rotated on `/api/v1/auth/token/refresh/` and blacklisted on `/api/v1/auth/logout/`.
- WebSocket connections pass the JWT access token via query parameter or subprotocol during handshake and are validated by ASGI middleware.
