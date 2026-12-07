import re
import time
from collections import Counter
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.audit.services import log_audit_event
from apps.projects.models import Project
from apps.tasks.models import Task, TimeEntry
from apps.tasks.services import create_task
from apps.workspaces.models import WorkspaceMember
from apps.workspaces.permissions import CONTRIBUTOR_ROLES

from .models import AIGeneration
from .providers import call_configured_llm

OPEN_STATUSES = (
    Task.Status.BACKLOG,
    Task.Status.TODO,
    Task.Status.IN_PROGRESS,
    Task.Status.IN_REVIEW,
    Task.Status.BLOCKED,
)


def _require_ai_access(project: Project, membership: WorkspaceMember | None, user) -> None:
    if project.is_personal:
        if user is None or project.personal_owner_id != user.id:
            raise PermissionDenied("You do not have permission to use AI on this personal project.")
        return
    if project.workspace and project.workspace.is_suspended:
        raise PermissionDenied("This workspace has been suspended.")
    if membership is None or membership.role not in CONTRIBUTOR_ROLES:
        raise PermissionDenied("Guests cannot run AI Assistant actions.")


def _record_generation(
    *,
    project: Project,
    user,
    feature: str,
    provider: str,
    model_name: str,
    prompt_input: dict,
    output_data: dict,
    started_at: float,
    request=None,
) -> AIGeneration:
    latency_ms = max(1, int((time.monotonic() - started_at) * 1000))
    gen = AIGeneration.objects.create(
        workspace=project.workspace,
        project=project,
        user=user,
        feature=feature,
        provider=provider,
        model_name=model_name,
        prompt_input=prompt_input,
        output_data=output_data,
        status=AIGeneration.Status.COMPLETED,
        latency_ms=latency_ms,
    )
    log_audit_event(
        action=f"ai.{feature}",
        actor=user,
        workspace_id=project.workspace_id,
        target_type="Project",
        target_id=str(project.id),
        metadata={"generation_id": str(gen.id), "provider": provider},
        request=request,
    )
    return gen


def _heuristic_generate_tasks(project: Project, description: str, max_tasks: int) -> list[dict]:
    """Generate structured, project-grounded tasks from a description."""
    source = (description or project.description or project.name).strip()
    clauses = [
        c.strip(" -•*\t\r\n")
        for c in re.split(r"[\n.;]+", source)
        if len(c.strip(" -•*\t\r\n")) >= 6
    ]

    suggested: list[dict] = []
    seen_titles: set[str] = set()

    def add_task(title: str, desc: str, priority: str, hours: str) -> None:
        key = title.lower()
        if key in seen_titles or len(suggested) >= max_tasks:
            return
        seen_titles.add(key)
        suggested.append(
            {
                "title": title[:255],
                "description": desc,
                "priority": priority,
                "estimated_hours": hours,
            }
        )

    for idx, clause in enumerate(clauses[: max(1, max_tasks - 2)]):
        short_title = clause[0].upper() + clause[1:]
        if len(short_title) > 90:
            short_title = short_title[:87].rstrip() + "..."
        lower = clause.lower()
        if any(w in lower for w in ("security", "auth", "payment", "urgent", "critical", "fix")):
            priority = Task.Priority.URGENT
            hours = "6.00"
        elif any(w in lower for w in ("api", "database", "schema", "deploy", "integration")):
            priority = Task.Priority.HIGH
            hours = "5.00"
        elif idx == 0:
            priority = Task.Priority.HIGH
            hours = "4.00"
        else:
            priority = Task.Priority.MEDIUM
            hours = "3.00"
        add_task(
            short_title,
            f"Deliver scope item for {project.name}: {clause}.",
            priority,
            hours,
        )

    # Fill standard delivery milestones up to max_tasks
    templates = [
        (
            f"Define technical scope & milestones for {project.name}",
            "Confirm requirements, dependencies, acceptance criteria, and target timeline.",
            Task.Priority.HIGH,
            "3.00",
        ),
        (
            f"Implement core functionality for {project.name}",
            "Build the primary user-facing and backend components described in the project brief.",
            Task.Priority.HIGH,
            "8.00",
        ),
        (
            f"Add automated tests & QA verification for {project.name}",
            "Cover happy paths, edge cases, and permission checks with automated tests.",
            Task.Priority.MEDIUM,
            "4.00",
        ),
        (
            f"Review security, performance & documentation for {project.name}",
            "Verify access controls, query efficiency, and update user/developer docs.",
            Task.Priority.MEDIUM,
            "3.00",
        ),
        (
            f"Prepare release & stakeholder handoff for {project.name}",
            "Validate staging deployment, release notes, and final stakeholder sign-off.",
            Task.Priority.LOW,
            "2.00",
        ),
    ]
    for title, desc, prio, hrs in templates:
        add_task(title, desc, prio, hrs)

    return suggested[:max_tasks]


def generate_tasks_from_description(
    *,
    project: Project,
    membership: WorkspaceMember | None,
    user,
    description: str = "",
    max_tasks: int = 6,
    request=None,
) -> AIGeneration:
    _require_ai_access(project, membership, user)
    started = time.monotonic()
    effective_desc = (description or project.description or "").strip()
    if not effective_desc:
        raise ValidationError(
            {"description": ["Provide a project description to generate tasks."]}
        )

    llm_data, provider, model_name = call_configured_llm(
        system_prompt=(
            "You are a senior technical project manager. Return JSON with key "
            "'suggested_tasks': a list of objects containing 'title', 'description', "
            "'priority' (low|medium|high|urgent), and 'estimated_hours' (string decimal)."
        ),
        user_prompt=(
            f"Project: {project.name}\nDescription: {effective_desc}\n"
            f"Generate up to {max_tasks} actionable tasks."
        ),
    )

    valid_priorities = {c[0] for c in Task.Priority.choices}
    suggested_tasks: list[dict] = []
    if llm_data and isinstance(llm_data.get("suggested_tasks"), list):
        for item in llm_data["suggested_tasks"][:max_tasks]:
            if isinstance(item, dict) and str(item.get("title", "")).strip():
                prio = str(item.get("priority", "medium")).lower()
                suggested_tasks.append(
                    {
                        "title": str(item["title"]).strip()[:255],
                        "description": str(item.get("description", "")).strip(),
                        "priority": prio if prio in valid_priorities else Task.Priority.MEDIUM,
                        "estimated_hours": str(item.get("estimated_hours", "3.00")),
                    }
                )

    if not suggested_tasks:
        provider = "heuristic"
        model_name = "built-in"
        suggested_tasks = _heuristic_generate_tasks(project, effective_desc, max_tasks)

    return _record_generation(
        project=project,
        user=user,
        feature=AIGeneration.Feature.GENERATE_TASKS,
        provider=provider,
        model_name=model_name,
        prompt_input={"description": effective_desc, "max_tasks": max_tasks},
        output_data={"suggested_tasks": suggested_tasks},
        started_at=started,
        request=request,
    )


@transaction.atomic
def apply_generated_tasks(
    *,
    project: Project,
    membership: WorkspaceMember | None,
    user,
    tasks_payload: list[dict],
    request=None,
) -> list[Task]:
    """Persist user-reviewed AI-generated tasks using the standard task service."""
    _require_ai_access(project, membership, user)
    created: list[Task] = []
    for item in tasks_payload:
        created.append(
            create_task(
                project=project,
                actor_membership=membership,
                actor_user=user,
                title=item["title"],
                description=item.get("description", ""),
                priority=item.get("priority", Task.Priority.MEDIUM),
                estimated_hours=item.get("estimated_hours"),
                request=request,
            )
        )
    return created


def suggest_task_priorities(
    *,
    project: Project,
    membership: WorkspaceMember | None,
    user,
    request=None,
) -> AIGeneration:
    _require_ai_access(project, membership, user)
    started = time.monotonic()
    today = timezone.localdate()

    open_tasks = list(
        Task.objects.filter(project=project, status__in=OPEN_STATUSES)
        .prefetch_related("blocking")
        .order_by("due_date", "-created_at")
    )

    suggestions: list[dict] = []
    for task in open_tasks:
        dependents_count = task.blocking.count()
        reasons: list[str] = []
        suggested = Task.Priority.MEDIUM

        if task.due_date and task.due_date < today:
            days_late = (today - task.due_date).days
            suggested = Task.Priority.URGENT
            reasons.append(f"Overdue by {days_late} day(s).")
        elif task.status == Task.Status.BLOCKED:
            suggested = Task.Priority.URGENT
            reasons.append("Currently blocked and needs immediate unblocking.")
        elif task.due_date and task.due_date <= today + timedelta(days=3):
            suggested = Task.Priority.HIGH
            reasons.append(f"Due soon ({task.due_date.isoformat()}).")
        elif dependents_count >= 2:
            suggested = Task.Priority.HIGH
            reasons.append(f"Blocks {dependents_count} downstream task(s).")
        elif dependents_count == 1:
            suggested = Task.Priority.HIGH
            reasons.append("Blocks 1 downstream task.")
        elif task.due_date and task.due_date > today + timedelta(days=21):
            suggested = Task.Priority.LOW
            reasons.append("Due date is more than 3 weeks away.")
        else:
            lower = f"{task.title} {task.description}".lower()
            if any(k in lower for k in ("security", "outage", "crash", "hotfix", "critical")):
                suggested = Task.Priority.URGENT
                reasons.append("Contains critical/security keywords.")
            elif any(k in lower for k in ("release", "launch", "migration", "billing")):
                suggested = Task.Priority.HIGH
                reasons.append("High business-impact deliverable.")
            else:
                reasons.append("Standard delivery priority based on current schedule.")

        suggestions.append(
            {
                "task_id": str(task.id),
                "title": task.title,
                "status": task.status,
                "current_priority": task.priority,
                "suggested_priority": suggested,
                "changed": task.priority != suggested,
                "reason": " ".join(reasons),
            }
        )

    return _record_generation(
        project=project,
        user=user,
        feature=AIGeneration.Feature.SUGGEST_PRIORITIES,
        provider="heuristic",
        model_name="built-in",
        prompt_input={"open_task_count": len(open_tasks)},
        output_data={"suggestions": suggestions},
        started_at=started,
        request=request,
    )


def generate_task_description(
    *,
    project: Project,
    membership: WorkspaceMember | None,
    user,
    title: str,
    context: str = "",
    request=None,
) -> AIGeneration:
    _require_ai_access(project, membership, user)
    started = time.monotonic()
    cleaned_title = title.strip()
    if not cleaned_title:
        raise ValidationError({"title": ["Task title cannot be blank."]})

    llm_data, provider, model_name = call_configured_llm(
        system_prompt=(
            "You are a technical product manager. Return JSON with key 'description' "
            "(a clear Markdown task description with Objective, Scope, and Acceptance Criteria)."
        ),
        user_prompt=(
            f"Project: {project.name} ({project.description})\n"
            f"Task title: {cleaned_title}\nAdditional context: {context}"
        ),
    )

    raw_desc = llm_data.get("description") if llm_data else None
    if isinstance(raw_desc, str) and raw_desc.strip():
        generated_desc = raw_desc.strip()
    else:
        provider = "heuristic"
        model_name = "built-in"
        extra = f"\n\n### Context\n{context.strip()}" if context.strip() else ""
        generated_desc = (
            f"### Objective\n"
            f"Complete **{cleaned_title}** for project **{project.name}**.\n"
            f"{extra}\n\n"
            f"### Scope & Implementation Notes\n"
            f"- Align implementation with existing architecture and workspace permissions.\n"
            f"- Handle validation, error states, and edge cases cleanly.\n"
            f"- Coordinate with dependent tasks and update task status as work progresses.\n\n"
            f"### Acceptance Criteria\n"
            f"- [ ] Core behavior for \"{cleaned_title}\" is implemented and verified.\n"
            f"- [ ] Automated tests cover happy path and failure cases.\n"
            f"- [ ] Documentation and activity updates are complete."
        )

    return _record_generation(
        project=project,
        user=user,
        feature=AIGeneration.Feature.GENERATE_DESCRIPTION,
        provider=provider,
        model_name=model_name,
        prompt_input={"title": cleaned_title, "context": context.strip()},
        output_data={"title": cleaned_title, "description": generated_desc},
        started_at=started,
        request=request,
    )


def summarize_project_progress(
    *,
    project: Project,
    membership: WorkspaceMember | None,
    user,
    request=None,
) -> AIGeneration:
    _require_ai_access(project, membership, user)
    started = time.monotonic()
    today = timezone.localdate()

    tasks = list(Task.objects.filter(project=project).exclude(status=Task.Status.CANCELLED))
    total = len(tasks)
    status_counts = Counter(t.status for t in tasks)
    done_count = status_counts.get(Task.Status.DONE, 0)
    in_progress_count = status_counts.get(Task.Status.IN_PROGRESS, 0)
    blocked_tasks = [t for t in tasks if t.status == Task.Status.BLOCKED]
    overdue_tasks = [
        t for t in tasks if t.status in OPEN_STATUSES and t.due_date and t.due_date < today
    ]
    completion_rate = round((done_count / total) * 100, 1) if total else 0.0

    highlights: list[str] = [
        f"{done_count} of {total} active tasks completed ({completion_rate}% completion rate).",
        f"{in_progress_count} task(s) currently in progress.",
    ]
    if project.deadline:
        days_left = (project.deadline - today).days
        if days_left < 0:
            highlights.append(f"Project deadline passed {abs(days_left)} day(s) ago.")
        else:
            highlights.append(
                f"{days_left} day(s) remaining until project deadline ({project.deadline})."
            )

    recommendations: list[str] = []
    if blocked_tasks:
        recommendations.append(
            f"Unblock {len(blocked_tasks)} blocked task(s): "
            + ", ".join(t.title for t in blocked_tasks[:3])
        )
    if overdue_tasks:
        recommendations.append(
            f"Prioritize {len(overdue_tasks)} overdue task(s) or revise due dates."
        )
    if not recommendations:
        recommendations.append("Project is tracking smoothly; maintain current sprint cadence.")

    summary_text = (
        f"Project '{project.name}' is currently {project.get_status_display()} at "
        f"{project.progress}% progress ({done_count}/{total} tasks done, "
        f"{len(blocked_tasks)} blocked, {len(overdue_tasks)} overdue)."
    )

    output = {
        "summary": summary_text,
        "metrics": {
            "total_tasks": total,
            "completed_tasks": done_count,
            "in_progress_tasks": in_progress_count,
            "blocked_tasks": len(blocked_tasks),
            "overdue_tasks": len(overdue_tasks),
            "completion_rate": completion_rate,
            "project_progress": project.progress,
        },
        "highlights": highlights,
        "recommendations": recommendations,
    }

    return _record_generation(
        project=project,
        user=user,
        feature=AIGeneration.Feature.SUMMARIZE_PROGRESS,
        provider="heuristic",
        model_name="built-in",
        prompt_input={"project_id": str(project.id)},
        output_data=output,
        started_at=started,
        request=request,
    )


def identify_deadline_risks(
    *,
    project: Project,
    membership: WorkspaceMember | None,
    user,
    request=None,
) -> AIGeneration:
    _require_ai_access(project, membership, user)
    started = time.monotonic()
    today = timezone.localdate()

    open_tasks = list(
        Task.objects.filter(project=project, status__in=OPEN_STATUSES)
        .prefetch_related("assignee_links__user", "dependencies__depends_on")
    )

    risks: list[dict] = []
    assignee_loads: Counter = Counter()

    for task in open_tasks:
        for link in task.assignee_links.all():
            assignee_loads[link.user.full_name or link.user.email] += 1

        if task.due_date and task.due_date < today:
            days_late = (today - task.due_date).days
            risks.append(
                {
                    "task_id": str(task.id),
                    "title": task.title,
                    "severity": "high",
                    "category": "overdue",
                    "detail": f"Task is overdue by {days_late} day(s) (due {task.due_date}).",
                    "mitigation": "Reassign or narrow scope and set a realistic recovery date.",
                }
            )
        elif task.status == Task.Status.BLOCKED:
            risks.append(
                {
                    "task_id": str(task.id),
                    "title": task.title,
                    "severity": "high",
                    "category": "blocked",
                    "detail": "Task is marked Blocked and cannot progress.",
                    "mitigation": "Escalate blocker to the Project Manager immediately.",
                }
            )
        elif (
            task.due_date
            and task.due_date <= today + timedelta(days=3)
            and task.status in (Task.Status.BACKLOG, Task.Status.TODO)
        ):
            risks.append(
                {
                    "task_id": str(task.id),
                    "title": task.title,
                    "severity": "medium",
                    "category": "due_soon_unstarted",
                    "detail": f"Due {task.due_date} but not yet started.",
                    "mitigation": "Move to In Progress today or adjust schedule.",
                }
            )

        for dep in task.dependencies.all():
            prereq = dep.depends_on
            if prereq.status != Task.Status.DONE and (
                task.due_date and prereq.due_date and prereq.due_date > task.due_date
            ):
                risks.append(
                    {
                        "task_id": str(task.id),
                        "title": task.title,
                        "severity": "high",
                        "category": "dependency_conflict",
                        "detail": (
                            f"Depends on '{prereq.title}' (due {prereq.due_date}) "
                            f"which is scheduled after this task's due date ({task.due_date})."
                        ),
                        "mitigation": "Resequence prerequisite deadline or parallelize work.",
                    }
                )

    for person, count in assignee_loads.items():
        if count >= 5:
            risks.append(
                {
                    "task_id": None,
                    "title": f"Workload concentration: {person}",
                    "severity": "medium",
                    "category": "overload",
                    "detail": f"{person} is assigned to {count} open tasks simultaneously.",
                    "mitigation": "Redistribute tasks across available project team members.",
                }
            )

    severity_order = {"high": 0, "medium": 1, "low": 2}
    risks.sort(key=lambda r: severity_order.get(r["severity"], 3))

    output = {
        "risk_count": len(risks),
        "high_risk_count": sum(1 for r in risks if r["severity"] == "high"),
        "risks": risks,
    }

    return _record_generation(
        project=project,
        user=user,
        feature=AIGeneration.Feature.DEADLINE_RISKS,
        provider="heuristic",
        model_name="built-in",
        prompt_input={"project_id": str(project.id)},
        output_data=output,
        started_at=started,
        request=request,
    )


def generate_weekly_report(
    *,
    project: Project,
    membership: WorkspaceMember | None,
    user,
    request=None,
) -> AIGeneration:
    _require_ai_access(project, membership, user)
    started = time.monotonic()
    now = timezone.now()
    week_ago = now - timedelta(days=7)
    today = timezone.localdate()
    next_week = today + timedelta(days=7)

    completed_this_week = list(
        Task.objects.filter(
            project=project,
            status=Task.Status.DONE,
            completed_at__gte=week_ago,
        ).order_by("-completed_at")
    )
    in_progress = list(
        Task.objects.filter(project=project, status=Task.Status.IN_PROGRESS).order_by("due_date")
    )
    upcoming = list(
        Task.objects.filter(
            project=project,
            status__in=OPEN_STATUSES,
            due_date__gte=today,
            due_date__lte=next_week,
        ).order_by("due_date")
    )
    blocked = list(Task.objects.filter(project=project, status=Task.Status.BLOCKED))

    hours_logged = (
        TimeEntry.objects.filter(
            task__project=project,
            logged_date__gte=today - timedelta(days=7),
        ).aggregate(total=Sum("hours"))["total"]
        or Decimal("0.00")
    ).quantize(Decimal("0.01"))

    completed_titles = [t.title for t in completed_this_week]
    in_progress_titles = [t.title for t in in_progress]
    upcoming_items = [
        {"title": t.title, "due_date": t.due_date.isoformat() if t.due_date else None}
        for t in upcoming
    ]
    blocked_titles = [t.title for t in blocked]

    upcoming_lines = (
        [f"- {u['title']} (due {u['due_date']})" for u in upcoming_items]
        if upcoming_items
        else ["- No tasks due in the next 7 days."]
    )

    lines = [
        f"# Weekly Project Report — {project.name}",
        f"**Period:** {(today - timedelta(days=7)).isoformat()} to {today.isoformat()}",
        f"**Overall Progress:** {project.progress}% | **Hours Logged (7d):** {hours_logged}h",
        "",
        f"## Completed This Week ({len(completed_titles)})",
        *(f"- {t}" for t in (completed_titles or ["No tasks completed in the last 7 days."])),
        "",
        f"## In Progress ({len(in_progress_titles)})",
        *(f"- {t}" for t in (in_progress_titles or ["No active in-progress tasks."])),
        "",
        f"## Upcoming Deadlines (Next 7 Days: {len(upcoming_items)})",
        *upcoming_lines,
        "",
        f"## Blockers ({len(blocked_titles)})",
        *(f"- {t}" for t in (blocked_titles or ["No active blockers."])),
    ]

    output = {
        "period_start": (today - timedelta(days=7)).isoformat(),
        "period_end": today.isoformat(),
        "project_progress": project.progress,
        "hours_logged": str(hours_logged),
        "completed_tasks": completed_titles,
        "in_progress_tasks": in_progress_titles,
        "upcoming_deadlines": upcoming_items,
        "blockers": blocked_titles,
        "markdown": "\n".join(lines),
    }

    return _record_generation(
        project=project,
        user=user,
        feature=AIGeneration.Feature.WEEKLY_REPORT,
        provider="heuristic",
        model_name="built-in",
        prompt_input={"project_id": str(project.id)},
        output_data=output,
        started_at=started,
        request=request,
    )
