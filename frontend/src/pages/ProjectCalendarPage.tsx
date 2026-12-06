import { ChevronLeft, ChevronRight } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { ProjectViewNav } from "@/components/layout/ProjectViewNav";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useProject } from "@/features/projects/api";
import { usePatchAnyTask, useProjectTasks } from "@/features/tasks/api";
import { useWorkspace } from "@/features/workspaces/api";
import { extractApiError } from "@/lib/api";
import { cn } from "@/lib/utils";
import { TASK_STATUS_LABELS, type Task } from "@/types/task";

type CalendarMode = "month" | "week";

function toISODate(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function getMonthGrid(anchor: Date): Date[] {
  const firstOfMonth = new Date(anchor.getFullYear(), anchor.getMonth(), 1);
  const start = new Date(firstOfMonth);
  start.setDate(firstOfMonth.getDate() - firstOfMonth.getDay());
  return Array.from({ length: 42 }, (_, idx) => {
    const d = new Date(start);
    d.setDate(start.getDate() + idx);
    return d;
  });
}

function getWeekGrid(anchor: Date): Date[] {
  const start = new Date(anchor);
  start.setDate(anchor.getDate() - anchor.getDay());
  return Array.from({ length: 7 }, (_, idx) => {
    const d = new Date(start);
    d.setDate(start.getDate() + idx);
    return d;
  });
}

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

export function ProjectCalendarPage() {
  const { projectId = "" } = useParams();
  const [mode, setMode] = useState<CalendarMode>("month");
  const [anchor, setAnchor] = useState(() => new Date());

  const projectQuery = useProject(projectId);
  const project = projectQuery.data;
  const workspaceQuery = useWorkspace(project?.workspace_id);
  const tasksQuery = useProjectTasks(projectId);
  const patchTask = usePatchAnyTask();

  const canEdit =
    workspaceQuery.data?.current_user_role !== "guest" && project?.status !== "archived";
  const tasks = useMemo(() => tasksQuery.data?.results ?? [], [tasksQuery.data?.results]);

  const days = useMemo(
    () => (mode === "month" ? getMonthGrid(anchor) : getWeekGrid(anchor)),
    [mode, anchor]
  );

  const tasksByDate = useMemo(() => {
    const map = new Map<string, Task[]>();
    for (const task of tasks) {
      if (!task.due_date) continue;
      const list = map.get(task.due_date) ?? [];
      list.push(task);
      map.set(task.due_date, list);
    }
    return map;
  }, [tasks]);

  const unscheduled = useMemo(() => tasks.filter((t) => !t.due_date), [tasks]);
  const todayStr = toISODate(new Date());

  const stepAnchor = (direction: -1 | 1) => {
    setAnchor((prev) => {
      const next = new Date(prev);
      if (mode === "month") {
        next.setMonth(prev.getMonth() + direction);
      } else {
        next.setDate(prev.getDate() + direction * 7);
      }
      return next;
    });
  };

  const headerLabel = anchor.toLocaleDateString(undefined, {
    month: "long",
    year: "numeric",
  });

  return (
    <div className="space-y-5">
      <ProjectViewNav projectId={projectId} />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Button size="sm" variant="outline" onClick={() => stepAnchor(-1)} aria-label="Previous">
            <ChevronLeft className="h-4 w-4" />
          </Button>
          <Button size="sm" variant="outline" onClick={() => setAnchor(new Date())}>
            Today
          </Button>
          <Button size="sm" variant="outline" onClick={() => stepAnchor(1)} aria-label="Next">
            <ChevronRight className="h-4 w-4" />
          </Button>
          <h2 className="text-lg font-semibold ml-2">{headerLabel}</h2>
        </div>

        <div className="flex gap-1">
          <Button
            size="sm"
            variant={mode === "month" ? "default" : "outline"}
            onClick={() => setMode("month")}
          >
            Month
          </Button>
          <Button
            size="sm"
            variant={mode === "week" ? "default" : "outline"}
            onClick={() => setMode("week")}
          >
            Week
          </Button>
        </div>
      </div>

      {patchTask.isError && (
        <Alert variant="destructive">{extractApiError(patchTask.error)}</Alert>
      )}

      <div className="rounded-lg border border-border overflow-hidden">
        <div className="grid grid-cols-7 bg-muted/50 border-b border-border text-xs font-semibold text-muted-foreground">
          {WEEKDAYS.map((day) => (
            <div key={day} className="p-2 text-center">
              {day}
            </div>
          ))}
        </div>

        <div className="grid grid-cols-7 divide-x divide-y divide-border">
          {days.map((day) => {
            const iso = toISODate(day);
            const dayTasks = tasksByDate.get(iso) ?? [];
            const isCurrentMonth = day.getMonth() === anchor.getMonth();
            const isToday = iso === todayStr;

            return (
              <div
                key={iso}
                className={cn(
                  "min-h-[7rem] p-2 space-y-1.5",
                  mode === "month" && !isCurrentMonth && "bg-muted/20 text-muted-foreground"
                )}
              >
                <div className="flex items-center justify-between text-xs">
                  <span
                    className={cn(
                      "inline-flex h-6 w-6 items-center justify-center rounded-full font-medium",
                      isToday && "bg-primary text-primary-foreground"
                    )}
                  >
                    {day.getDate()}
                  </span>
                </div>

                <div className="space-y-1">
                  {dayTasks.map((task) => (
                    <div
                      key={task.id}
                      className="rounded border border-border bg-background p-1.5 text-xs space-y-1 shadow-sm"
                    >
                      <Link
                        to={`/tasks/${task.id}`}
                        className="block font-medium truncate hover:text-primary hover:underline"
                      >
                        {task.title}
                      </Link>
                      {canEdit && (
                        <input
                          aria-label={`Reschedule ${task.title}`}
                          type="date"
                          value={task.due_date ?? ""}
                          onChange={(e) =>
                            patchTask.mutate({
                              taskId: task.id,
                              payload: { due_date: e.target.value || null },
                            })
                          }
                          className="w-full text-[11px] bg-transparent border border-border/60 rounded px-1 py-0.5"
                        />
                      )}
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {unscheduled.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              Unscheduled tasks ({unscheduled.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {unscheduled.map((task) => (
              <div
                key={task.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border p-2.5 text-sm"
              >
                <div>
                  <Link to={`/tasks/${task.id}`} className="font-medium hover:underline">
                    {task.title}
                  </Link>
                  <span className="ml-2 text-xs text-muted-foreground">
                    {TASK_STATUS_LABELS[task.status]}
                  </span>
                </div>
                {canEdit && (
                  <input
                    aria-label={`Set due date for ${task.title}`}
                    type="date"
                    value=""
                    onChange={(e) => {
                      if (e.target.value) {
                        patchTask.mutate({
                          taskId: task.id,
                          payload: { due_date: e.target.value },
                        });
                      }
                    }}
                    className="h-8 rounded border border-border bg-background px-2 text-xs"
                  />
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
