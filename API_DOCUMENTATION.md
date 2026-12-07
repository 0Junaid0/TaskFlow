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
- `/api/v1/platform/` — Platform Administration (`IsPlatformAdmin`, fully audited)
  - `GET /api/v1/platform/analytics/` — Platform-wide user/workspace/project/task/audit metrics
  - `GET /api/v1/platform/users/` — Paginated user directory with search & suspension/role filters
  - `POST /api/v1/platform/users/<user_id>/suspend/` & `/reactivate/` — Suspend (revokes all sessions) or reactivate user
  - `GET /api/v1/platform/workspaces/` — All workspaces summary
  - `POST /api/v1/platform/workspaces/<workspace_id>/suspend/` & `/reactivate/` — Suspend or reactivate workspace
  - `GET /api/v1/platform/audit-logs/` — Filterable platform-wide audit trail
- `/api/v1/workspaces/` — Multi-tenant workspaces & RBAC (Implemented in Phase 3)
  - `GET / POST /api/v1/workspaces/` — List user's workspaces (filterable by `is_archived`, searchable by `search`) / Create workspace
  - `GET / PATCH / DELETE /api/v1/workspaces/<workspace_id>/` — Workspace detail / update settings / delete (Owner only, requires `confirm_name`)
  - `POST /api/v1/workspaces/<workspace_id>/archive/` & `/unarchive/` — Archive / restore workspace (Owner/Admin)
  - `POST /api/v1/workspaces/<workspace_id>/transfer-ownership/` — Transfer ownership (Owner only, requires `confirm_name`)
  - `POST /api/v1/workspaces/<workspace_id>/logo/` — Upload/replace workspace logo (Owner/Admin)
  - `GET /api/v1/workspaces/<workspace_id>/members/` — List members
  - `PATCH / DELETE /api/v1/workspaces/<workspace_id>/members/<member_id>/` — Change role / remove member (or leave workspace)
  - `GET / POST /api/v1/workspaces/<workspace_id>/invitations/` — List or create invitations (Owner/Admin)
  - `DELETE /api/v1/workspaces/<workspace_id>/invitations/<invitation_id>/` — Revoke pending invitation
  - `GET /api/v1/workspaces/invitations/mine/` — List pending invitations for authenticated user
  - `POST /api/v1/workspaces/invitations/accept/` & `/reject/` — Accept or decline invitation
  - `GET /api/v1/workspaces/<workspace_id>/activity/` — Paginated workspace audit activity feed
- `/api/v1/projects/` — Project management (Implemented in Phase 4)
  - `GET / POST /api/v1/projects/personal/` — List/create isolated personal projects for Individual Users
  - `GET / POST /api/v1/projects/<project_id>/invitations/` & `DELETE /invitations/<invitation_id>/` — Project-specific & Guest invitations
  - `POST /api/v1/projects/invitations/accept/` & `/reject/` — Accept/decline single-use project invitation
  - `GET / POST /api/v1/workspaces/<workspace_id>/projects/` — List/filter/search/sort projects in workspace / Create project (Owner/Admin/PM)
  - `GET / PATCH / DELETE /api/v1/projects/<project_id>/` — Project overview / update / delete (Owner/Admin with `confirm_name`)
  - `POST /api/v1/projects/<project_id>/archive/` & `/unarchive/` — Archive or restore project
  - `GET / POST /api/v1/projects/<project_id>/members/` — List or add workspace members to project
  - `DELETE /api/v1/projects/<project_id>/members/<member_id>/` — Remove project member
  - `GET /api/v1/projects/<project_id>/activity/` — Paginated project activity feed
- `/api/v1/tasks/` — Task management (Implemented in Phase 5)
  - `GET / POST /api/v1/workspaces/<workspace_id>/labels/` & `DELETE /labels/<label_id>/` — Workspace labels
  - `GET / POST /api/v1/projects/<project_id>/tasks/` — List/filter/search/sort project tasks & create task
  - `POST /api/v1/projects/<project_id>/tasks/bulk/` — Bulk update (`status`, `priority`, `assignee_id`) or bulk delete
  - `GET / PATCH / DELETE /api/v1/tasks/<task_id>/` — Task detail, edit (including assignees/labels), delete
  - `POST /api/v1/tasks/<task_id>/duplicate/` — Duplicate task
  - `POST /api/v1/tasks/<task_id>/dependencies/` & `DELETE /dependencies/<dependency_id>/` — Cycle-checked dependencies
  - `GET / POST /api/v1/tasks/<task_id>/time-entries/` & `DELETE /time-entries/<entry_id>/` — Time tracking
  - `GET /api/v1/tasks/<task_id>/activity/` — Task activity feed
- `/api/v1/collaboration/` — Comments, attachments & WebSockets (Implemented in Phase 7)
  - `GET / POST /api/v1/tasks/<task_id>/comments/` — List or create comments (resolves workspace `@email` mentions)
  - `PATCH / DELETE /api/v1/collaboration/comments/<comment_id>/` — Edit or delete comment
  - `GET / POST /api/v1/tasks/<task_id>/attachments/` — List or upload validated file attachments (≤ 10 MB)
  - `DELETE /api/v1/collaboration/attachments/<attachment_id>/` — Delete attachment
  - WebSockets: `ws/projects/<project_id>/?token=<jwt>` & `ws/notifications/?token=<jwt>`
- `/api/v1/notifications/` — Notifications & preferences (Implemented in Phase 7)
  - `GET /api/v1/notifications/` & `GET /api/v1/notifications/unread-count/`
  - `POST /api/v1/notifications/<notification_id>/read/` & `POST /api/v1/notifications/read-all/`
  - `GET / PATCH /api/v1/notifications/preferences/`
- `/api/v1/analytics/` — Workspace & project analytics (Implemented in Phase 8)
  - `GET /api/v1/analytics/personal/dashboard/` — Personal productivity analytics (isolated to personal projects)
  - `GET /api/v1/analytics/workspaces/<workspace_id>/dashboard/` (optional `?project_id=<uuid>`) — Real DB KPIs, 7-day trend, status/priority counts, project progress, and team workload (Guests excluded)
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
