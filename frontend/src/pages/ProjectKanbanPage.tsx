import {
  DndContext,
  PointerSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import { CSS } from "@dnd-kit/utilities";
import { Calendar, GripVertical, Plus, Search } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { ProjectViewNav } from "@/components/layout/ProjectViewNav";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useProject } from "@/features/projects/api";
import { useCreateTask, usePatchAnyTask, useProjectTasks } from "@/features/tasks/api";
import { useWorkspace, useWorkspaceMembers } from "@/features/workspaces/api";
import { extractApiError } from "@/lib/api";
import { cn } from "@/lib/utils";
import {
  TASK_PRIORITY_LABELS,
  TASK_STATUS_LABELS,
  type Task,
  type TaskPriority,
  type TaskStatus,
} from "@/types/task";

const BOARD_COLUMNS: TaskStatus[] = [
  "backlog",
  "todo",
  "in_progress",
  "in_review",
  "blocked",
  "done",
  "cancelled",
];

const PRIORITY_BADGE_STYLES: Record<TaskPriority, string> = {
  low: "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
  medium: "bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300",
  high: "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300",
  urgent: "bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300",
};

function KanbanCard({ task, canEdit }: { task: Task; canEdit: boolean }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({
    id: task.id,
    disabled: !canEdit,
    data: { task },
  });

  const style = transform ? { transform: CSS.Translate.toString(transform) } : undefined;

  return (
    <div
      ref={setNodeRef}
      style={style}
      className={cn(
        "rounded-md border border-border bg-background p-3 shadow-sm space-y-2 transition-opacity",
        isDragging && "opacity-50 ring-2 ring-primary"
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <Link
          to={`/tasks/${task.id}`}
          className="text-sm font-medium hover:text-primary hover:underline leading-snug"
        >
          {task.title}
        </Link>
        {canEdit && (
          <button
            type="button"
            aria-label={`Drag ${task.title}`}
            className="text-muted-foreground hover:text-foreground cursor-grab active:cursor-grabbing shrink-0"
            {...listeners}
            {...attributes}
          >
            <GripVertical className="h-4 w-4" />
          </button>
        )}
      </div>

      {task.labels.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {task.labels.map((lbl) => (
            <span
              key={lbl.id}
              className="rounded px-1.5 py-0.5 text-[10px] font-medium border border-border"
            >
              {lbl.name}
            </span>
          ))}
        </div>
      )}

      <div className="flex items-center justify-between gap-2 text-xs pt-1">
        <span className={cn("rounded px-1.5 py-0.5 font-medium", PRIORITY_BADGE_STYLES[task.priority])}>
          {TASK_PRIORITY_LABELS[task.priority]}
        </span>
        <div className="flex items-center gap-2 text-muted-foreground">
          {task.due_date && (
            <span className="inline-flex items-center gap-1">
              <Calendar className="h-3 w-3" />
              {task.due_date}
            </span>
          )}
          {task.assignees.length > 0 && (
            <span className="inline-flex -space-x-1">
              {task.assignees.slice(0, 3).map((a) => (
                <span
                  key={a.id}
                  title={a.full_name || a.email}
                  className="h-5 w-5 rounded-full bg-primary/15 text-primary border border-background flex items-center justify-center text-[10px] font-semibold"
                >
                  {(a.first_name?.[0] || a.email[0]).toUpperCase()}
                </span>
              ))}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}

function KanbanColumn({
  status,
  tasks,
  canEdit,
  onQuickAdd,
  isCreating,
}: {
  status: TaskStatus;
  tasks: Task[];
  canEdit: boolean;
  onQuickAdd: (status: TaskStatus, title: string) => Promise<void>;
  isCreating: boolean;
}) {
  const { isOver, setNodeRef } = useDroppable({ id: status });
  const [adding, setAdding] = useState(false);
  const [newTitle, setNewTitle] = useState("");

  const handleSubmit = async () => {
    if (!newTitle.trim()) return;
    await onQuickAdd(status, newTitle.trim());
    setNewTitle("");
    setAdding(false);
  };

  return (
    <div
      ref={setNodeRef}
      className={cn(
        "flex flex-col w-72 shrink-0 rounded-lg border border-border bg-muted/30 p-3 space-y-3 min-h-[26rem]",
        isOver && "border-primary bg-primary/5"
      )}
    >
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold">{TASK_STATUS_LABELS[status]}</h2>
        <span className="rounded-full bg-muted px-2 py-0.5 text-xs font-medium text-muted-foreground">
          {tasks.length}
        </span>
      </div>

      <div className="flex-1 space-y-2">
        {tasks.map((task) => (
          <KanbanCard key={task.id} task={task} canEdit={canEdit} />
        ))}
      </div>

      {canEdit && (
        <div>
          {adding ? (
            <div className="space-y-2">
              <Input
                aria-label={`New task in ${TASK_STATUS_LABELS[status]}`}
                placeholder="Task title..."
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") handleSubmit();
                  if (e.key === "Escape") setAdding(false);
                }}
              />
              <div className="flex gap-1.5">
                <Button size="sm" onClick={handleSubmit} disabled={isCreating || !newTitle.trim()}>
                  Add
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setAdding(false)}>
                  Cancel
                </Button>
              </div>
            </div>
          ) : (
            <Button
              size="sm"
              variant="ghost"
              className="w-full justify-start text-muted-foreground"
              onClick={() => setAdding(true)}
            >
              <Plus className="h-3.5 w-3.5 mr-1" />
              Add task
            </Button>
          )}
        </div>
      )}
    </div>
  );
}

export function ProjectKanbanPage() {
  const { projectId = "" } = useParams();
  const [search, setSearch] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [assigneeFilter, setAssigneeFilter] = useState("");

  const projectQuery = useProject(projectId);
  const project = projectQuery.data;
  const workspaceQuery = useWorkspace(project?.workspace_id);
  const membersQuery = useWorkspaceMembers(project?.workspace_id);
  const tasksQuery = useProjectTasks(projectId, {
    search: search || undefined,
    priority: priorityFilter || undefined,
    assignee: assigneeFilter || undefined,
    top_level_only: true,
  });

  const patchTask = usePatchAnyTask();
  const createTask = useCreateTask(projectId);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } })
  );

  const canEdit =
    workspaceQuery.data?.current_user_role !== "guest" && project?.status !== "archived";
  const tasks = tasksQuery.data?.results ?? [];
  const members = membersQuery.data?.results ?? [];

  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    if (!over || !canEdit) return;
    const taskId = String(active.id);
    const targetStatus = String(over.id) as TaskStatus;
    const draggedTask = tasks.find((t) => t.id === taskId);
    if (!draggedTask || draggedTask.status === targetStatus) return;

    patchTask.mutate({ taskId, payload: { status: targetStatus } });
  };

  return (
    <div className="space-y-5">
      <ProjectViewNav projectId={projectId} />

      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px] max-w-sm">
          <Search className="h-4 w-4 text-muted-foreground absolute left-3 top-3" />
          <Input
            aria-label="Search board tasks"
            placeholder="Search tasks..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>
        <select
          aria-label="Filter by priority"
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
          className="h-10 rounded-md border border-border bg-background px-3 text-sm"
        >
          <option value="">All priorities</option>
          {(["low", "medium", "high", "urgent"] as TaskPriority[]).map((p) => (
            <option key={p} value={p}>
              {TASK_PRIORITY_LABELS[p]}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by assignee"
          value={assigneeFilter}
          onChange={(e) => setAssigneeFilter(e.target.value)}
          className="h-10 rounded-md border border-border bg-background px-3 text-sm"
        >
          <option value="">All assignees</option>
          {members.map((m) => (
            <option key={m.user.id} value={m.user.id}>
              {m.user.full_name || m.user.email}
            </option>
          ))}
        </select>
      </div>

      {patchTask.isError && (
        <Alert variant="destructive">{extractApiError(patchTask.error)}</Alert>
      )}

      {tasksQuery.isLoading ? (
        <div className="flex gap-4 overflow-x-auto pb-4">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="w-72 h-96 shrink-0 rounded-lg bg-muted/40 animate-pulse" />
          ))}
        </div>
      ) : (
        <DndContext sensors={sensors} onDragEnd={handleDragEnd}>
          <div className="flex gap-4 overflow-x-auto pb-4">
            {BOARD_COLUMNS.map((colStatus) => (
              <KanbanColumn
                key={colStatus}
                status={colStatus}
                tasks={tasks.filter((t) => t.status === colStatus)}
                canEdit={Boolean(canEdit)}
                isCreating={createTask.isPending}
                onQuickAdd={async (status, title) => {
                  await createTask.mutateAsync({ status, title });
                }}
              />
            ))}
          </div>
        </DndContext>
      )}
    </div>
  );
}
