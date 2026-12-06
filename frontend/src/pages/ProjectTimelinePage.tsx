import { AlertTriangle, Link2 } from "lucide-react";
import { useMemo } from "react";
import { Link, useParams } from "react-router-dom";

import { ProjectViewNav } from "@/components/layout/ProjectViewNav";
import { Alert } from "@/components/ui/alert";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useProjectTasks } from "@/features/tasks/api";
import { extractApiError } from "@/lib/api";
import { cn } from "@/lib/utils";
import { TASK_STATUS_LABELS, type Task } from "@/types/task";

function parseDateMs(value: string | null): number | null {
  if (!value) return null;
  const ts = Date.parse(`${value}T00:00:00Z`);
  return Number.isNaN(ts) ? null : ts;
}

export function ProjectTimelinePage() {
  const { projectId = "" } = useParams();
  const tasksQuery = useProjectTasks(projectId, { ordering: "due_date" });
  const tasks = useMemo(() => tasksQuery.data?.results ?? [], [tasksQuery.data?.results]);

  const { scheduled, unscheduled, minMs, maxMs, conflictsByTask } = useMemo(() => {
    const byId = new Map<string, Task>(tasks.map((t) => [t.id, t]));
    const todayMs = Date.parse(`${new Date().toISOString().slice(0, 10)}T00:00:00Z`);
    const conflicts = new Map<string, string[]>();

    const sched: Array<{ task: Task; startMs: number; endMs: number }> = [];
    const unsched: Task[] = [];

    for (const task of tasks) {
      const sMs = parseDateMs(task.start_date);
      const eMs = parseDateMs(task.due_date);
      if (sMs === null && eMs === null) {
        unsched.push(task);
        continue;
      }
      const startMs = sMs ?? eMs!;
      const endMs = Math.max(startMs, eMs ?? sMs!);
      sched.push({ task, startMs, endMs });

      const reasons: string[] = [];
      if (eMs !== null && eMs < todayMs && task.status !== "done" && task.status !== "cancelled") {
        reasons.push("Task is overdue");
      }
      for (const dep of task.dependencies) {
        const prereq = byId.get(dep.depends_on_id);
        const prereqDue = prereq ? parseDateMs(prereq.due_date) : null;
        if (prereqDue !== null && startMs < prereqDue) {
          reasons.push(`Starts before prerequisite "${dep.depends_on_title}" is due`);
        }
      }
      if (reasons.length > 0) {
        conflicts.set(task.id, reasons);
      }
    }

    const allStart = sched.map((x) => x.startMs);
    const allEnd = sched.map((x) => x.endMs);
    const dayMs = 24 * 60 * 60 * 1000;
    const min = allStart.length ? Math.min(...allStart) - dayMs : todayMs;
    const max = allEnd.length ? Math.max(...allEnd) + dayMs : todayMs + 14 * dayMs;

    return {
      scheduled: sched,
      unscheduled: unsched,
      minMs: min,
      maxMs: Math.max(max, min + dayMs),
      conflictsByTask: conflicts,
    };
  }, [tasks]);

  const totalSpan = maxMs - minMs;

  return (
    <div className="space-y-5">
      <ProjectViewNav projectId={projectId} />

      {tasksQuery.isError && (
        <Alert variant="destructive">{extractApiError(tasksQuery.error)}</Alert>
      )}

      {conflictsByTask.size > 0 && (
        <Alert variant="destructive" className="flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>
            Detected scheduling conflicts on {conflictsByTask.size}{" "}
            {conflictsByTask.size === 1 ? "task" : "tasks"} (overdue or starting before a
            prerequisite deadline).
          </span>
        </Alert>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Timeline</CardTitle>
          <CardDescription>
            {scheduled.length > 0
              ? `Range: ${new Date(minMs).toISOString().slice(0, 10)} → ${new Date(maxMs)
                  .toISOString()
                  .slice(0, 10)}`
              : "Set start or due dates on tasks to plot them on the timeline."}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {scheduled.length === 0 ? (
            <p className="text-sm text-muted-foreground py-6 text-center">
              No scheduled tasks yet. Add start or due dates in Task Detail or List view.
            </p>
          ) : (
            scheduled.map(({ task, startMs, endMs }) => {
              const leftPct = ((startMs - minMs) / totalSpan) * 100;
              const widthPct = Math.max(4, ((endMs - startMs) / totalSpan) * 100);
              const taskConflicts = conflictsByTask.get(task.id) ?? [];

              return (
                <div key={task.id} className="space-y-1.5 border-b border-border last:border-0 pb-3">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                    <div className="flex items-center gap-2 min-w-0">
                      <Link
                        to={`/tasks/${task.id}`}
                        className="font-medium hover:text-primary hover:underline truncate"
                      >
                        {task.title}
                      </Link>
                      <span className="text-xs text-muted-foreground">
                        ({TASK_STATUS_LABELS[task.status]})
                      </span>
                      {taskConflicts.length > 0 && (
                        <span
                          title={taskConflicts.join("; ")}
                          className="inline-flex items-center gap-1 rounded-full bg-red-500/10 text-red-600 dark:text-red-400 px-2 py-0.5 text-xs font-medium"
                        >
                          <AlertTriangle className="h-3 w-3" />
                          Conflict
                        </span>
                      )}
                    </div>
                    <span className="text-xs text-muted-foreground">
                      {task.start_date ?? task.due_date} → {task.due_date ?? task.start_date}
                    </span>
                  </div>

                  <div className="relative h-6 w-full rounded bg-muted/50 overflow-hidden">
                    <div
                      className={cn(
                        "absolute top-1 bottom-1 rounded px-2 text-[11px] font-medium flex items-center truncate",
                        taskConflicts.length > 0
                          ? "bg-red-500 text-white"
                          : task.status === "done"
                            ? "bg-emerald-500 text-white"
                            : "bg-primary text-primary-foreground"
                      )}
                      style={{ left: `${leftPct}%`, width: `${Math.min(100 - leftPct, widthPct)}%` }}
                    >
                      {task.title}
                    </div>
                  </div>

                  {task.dependencies.length > 0 && (
                    <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                      <Link2 className="h-3.5 w-3.5" />
                      <span>Depends on:</span>
                      {task.dependencies.map((d) => (
                        <Link
                          key={d.id}
                          to={`/tasks/${d.depends_on_id}`}
                          className="rounded border border-border px-1.5 py-0.5 hover:text-primary"
                        >
                          {d.depends_on_title}
                        </Link>
                      ))}
                    </div>
                  )}

                  {taskConflicts.length > 0 && (
                    <p className="text-xs text-red-600 dark:text-red-400">
                      {taskConflicts.join(" · ")}
                    </p>
                  )}
                </div>
              );
            })
          )}
        </CardContent>
      </Card>

      {unscheduled.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              Unscheduled tasks ({unscheduled.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {unscheduled.map((task) => (
              <Link
                key={task.id}
                to={`/tasks/${task.id}`}
                className="rounded-md border border-border px-2.5 py-1 text-xs hover:border-primary"
              >
                {task.title}
              </Link>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
