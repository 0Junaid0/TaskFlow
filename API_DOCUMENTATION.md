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
- `/api/v1/auth/` — Authentication & user profile (Implemented in Phase 2)
  - `POST /api/v1/auth/register/` — Register account, issue JWT tokens, queue verification email
  - `POST /api/v1/auth/login/` — Authenticate and issue JWT access & refresh tokens
  - `POST /api/v1/auth/logout/` — Revoke (blacklist) refresh token
  - `POST /api/v1/auth/token/refresh/` — Rotate refresh token and issue new access token
  - `POST /api/v1/auth/email/verify/` — Verify email with single-use token
  - `POST /api/v1/auth/email/resend/` — Resend verification email (authenticated)
  - `POST /api/v1/auth/password/reset/` — Request password reset email (generic 200)
  - `POST /api/v1/auth/password/reset/confirm/` — Confirm reset with token & revoke sessions
  - `POST /api/v1/auth/password/change/` — Change password for authenticated user
  - `GET / PATCH /api/v1/auth/me/` — Retrieve or update user & profile fields
  - `POST /api/v1/auth/me/avatar/` — Upload/replace profile avatar (JPEG/PNG/WebP, ≤ 2 MB)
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
