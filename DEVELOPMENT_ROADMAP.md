# Development Roadmap — TaskFlow

1. **Phase 1: Project Initialization & Infrastructure** (Complete)
   - Architecture, database design, API conventions, Docker, Django modular monolith, React + Vite + TS frontend, PostgreSQL/Redis config, health check, initial CI.
2. **Phase 2: Authentication** (Complete)
   - Custom User & Profile, hashed AccountActionToken, AuditLog, JWT register/login/logout/refresh rotation, email verification, password reset & change, avatar upload, frontend auth & profile flows.
3. **Phase 3: Workspace Management** (Complete)
   - Workspace CRUD, archival/deletion safeguards, workspace switcher, invitations, RBAC (`Owner`, `Admin`, `Project Manager`, `Member`, `Guest`), tenant-isolated selectors/permissions, activity logs, frontend workspace UI.
4. **Phase 4: Project Management** (Complete)
   - Project & ProjectMember models, status lifecycle (`Planning`, `Active`, `On Hold`, `Completed`, `Archived`), project managers, member assignments, progress tracking, activity history, tenant-isolated RBAC, frontend Project List & Overview UI.
5. **Phase 5: Task Management** (Complete)
   - Tasks, subtasks, multiple assignees, workspace labels, cycle-checked dependencies, time tracking, duplication, bulk operations, automatic project progress recalculation, due-date reminder Celery task, search/filtering, Task Detail UI.
6. **Phase 6: Kanban & List Views (+ Calendar & Timeline)** (Complete)
   - Drag-and-drop Kanban (`dnd-kit`) with PostgreSQL persistence, sortable/filterable inline-editable List view with pagination & bulk actions, Calendar view (Month/Week + due-date rescheduling), Timeline view (dependencies + scheduling conflict detection), shared Project View navigation tabs.
7. **Phase 7: Collaboration & Notifications** (Complete)
   - Task comments with workspace-scoped `@email` mentions, validated file attachments, JWT-authenticated Django Channels WebSockets, in-app & Celery async email notifications, notification preferences, Notifications center & Task Comments/Attachments UI.
8. **Phase 8: Analytics** (Complete)
   - Real DB-backed KPIs (projects, tasks, overdue, assigned, weekly completion rate & 7-day trend), team workload, project progress, status/priority breakdowns, Recharts Analytics Dashboard UI.
9. **Phase 9: AI Assistant** (Next)
   - Provider abstraction, task generation (with user review), priority/description suggestions, progress summaries, deadline risk detection, weekly reports.
10. **Phase 10: Testing, Optimization & Deployment**
    - ≥80% backend coverage, Playwright E2E, query & bundle optimization, production Docker/CI hardening.
