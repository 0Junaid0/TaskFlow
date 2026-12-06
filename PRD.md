# Product Requirements Document (PRD) — TaskFlow

## 1. Overview
**Product Name**: TaskFlow  
**Tagline**: Plan smarter. Collaborate better. Deliver faster.  
**Product Type**: Multi-tenant Project Management SaaS  

## 2. Target Audience
- Individual developers & freelancers
- Software development teams
- Startups & SMBs
- Project managers

## 3. Core Capabilities
1. **Authentication & Accounts**: Registration, JWT auth with refresh rotation & revocation, email verification, password reset, user profile & avatar.
2. **Multi-Tenant Workspaces**: Isolated workspaces, workspace switching, member invitations, role-based access control (`Owner`, `Admin`, `Project Manager`, `Member`, `Guest`), workspace settings & activity.
3. **Project Management**: Project lifecycle (`Planning`, `Active`, `On Hold`, `Completed`, `Archived`), project managers, member assignments, deadlines, progress tracking.
4. **Task Management**: Tasks & subtasks, statuses (`Backlog`, `To Do`, `In Progress`, `In Review`, `Done`, `Cancelled`), priorities (`Low`, `Medium`, `High`, `Urgent`), multiple assignees, labels, dependencies, time tracking, bulk operations, activity history.
5. **Project Views**: Kanban board (drag-and-drop), List view (sortable/filterable/inline edit), Calendar view, Timeline view.
6. **Real-Time Collaboration & Notifications**: Comments, `@mentions`, file attachments, WebSocket updates via Django Channels, in-app & email notifications via Celery.
7. **Analytics**: Workspace & project KPIs, team workload, priority/status breakdowns, completion rates.
8. **AI Assistant (Optional)**: Provider-abstracted task generation, priority suggestions, description drafting, progress summaries, risk detection, weekly reports. Core product operates without AI credentials.
