# Database Design — TaskFlow

## 1. Conventions
- **Primary Keys**: `UUIDField(primary_key=True, default=uuid.uuid4, editable=False)` on all major entities.
- **Timestamps**: `created_at` (`auto_now_add=True`) and `updated_at` (`auto_now=True`) on mutable entities.
- **Database Engine**: PostgreSQL (with `django.db.backends.postgresql` in production/Docker; SQLite fallback only if explicitly configured for isolated unit tests).
- **Transactions**: All multi-table mutations wrapped in `django.db.transaction.atomic()`.

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    User ||--|| UserProfile : has
    User ||--o{ WorkspaceMember : belongs_to
    Workspace ||--o{ WorkspaceMember : has
    Workspace ||--o{ WorkspaceInvitation : sends
    Workspace ||--o{ Project : contains
    Workspace ||--o{ Label : defines
    Project ||--o{ ProjectMember : has
    User ||--o{ ProjectMember : participates
    Project ||--o{ Task : contains
    Task ||--o{ Task : subtasks
    Task ||--o{ TaskAssignee : assigned_to
    User ||--o{ TaskAssignee : receives
    Task ||--o{ TaskLabel : tagged_with
    Label ||--o{ TaskLabel : applied_to
    Task ||--o{ TaskComment : has
    Task ||--o{ TaskAttachment : has
    Task ||--o{ TaskDependency : depends_on
    Task ||--o{ TimeEntry : logs
    Task ||--o{ TaskActivityLog : records
    User ||--o{ Notification : receives
    User ||--|| NotificationPreference : configures
    Workspace ||--o{ AIGeneration : tracks
    Workspace ||--o{ AuditLog : records
```

## 3. Core Entities Summary

| Entity | App | Key Constraints & Indexes |
| :--- | :--- | :--- |
| `User`, `UserProfile` | `accounts` | Unique `email`; `is_email_verified`, `avatar` |
| `Workspace`, `WorkspaceMember`, `WorkspaceInvitation` | `workspaces` | Unique `(workspace, user)`; unique `(workspace, email, status)` for pending invites; role enum |
| `Project`, `ProjectMember` | `projects` | FK `workspace`; unique `(project, user)`; status/priority enums; index `(workspace, status)` |
| `Task`, `TaskAssignee`, `Label`, `TaskLabel`, `TaskDependency`, `TimeEntry`, `TaskActivityLog` | `tasks` | FK `project`, self-FK `parent_task`; unique `(task, user)` & `(task, label)` & `(task, depends_on)`; indexes on `(project, status)`, `(due_date)` |
| `TaskComment`, `TaskAttachment` | `collaboration` | FK `task`, `author`/`uploader`; mentions M2M; file size/type validation |
| `Notification`, `NotificationPreference` | `notifications` | FK `recipient`, `workspace`; index `(recipient, is_read, created_at)` |
| `AIGeneration` | `ai_assistant` | FK `workspace`, `user`, optional `project`; token/status tracking |
| `AuditLog` | `audit` | FK `workspace`, `actor`; `action`, `target_type`, `target_id`, `metadata` JSONB |
