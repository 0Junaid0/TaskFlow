import { ArrowUpDown, ChevronLeft, ChevronRight, Search, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { ProjectViewNav } from "@/components/layout/ProjectViewNav";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useProject, useProjectMembers } from "@/features/projects/api";
import { useBulkOperateTasks, usePatchAnyTask, useProjectTasks } from "@/features/tasks/api";
import { useWorkspace } from "@/features/workspaces/api";
import { extractApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import {
  TASK_PRIORITY_LABELS,
  TASK_STATUS_LABELS,
  type TaskPriority,
  type TaskStatus,
} from "@/types/task";

const STATUSES: TaskStatus[] = [
  "backlog",
  "todo",
  "in_progress",
  "in_review",
  "blocked",
  "done",
  "cancelled",
];
const PRIORITIES: TaskPriority[] = ["low", "medium", "high", "urgent"];

export function ProjectListPage() {
  const { projectId = "" } = useParams();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [assigneeFilter, setAssigneeFilter] = useState("");
  const [ordering, setOrdering] = useState("-created_at");
  const [page, setPage] = useState(1);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [bulkStatus, setBulkStatus] = useState<TaskStatus>("done");

  const currentUser = useAuthStore((s) => s.user);
  const projectQuery = useProject(projectId);
  const project = projectQuery.data;
  const workspaceQuery = useWorkspace(project?.workspace_id);
  const membersQuery = useProjectMembers(projectId);

  const tasksQuery = useProjectTasks(projectId, {
    search: search || undefined,
    status: statusFilter || undefined,
    priority: priorityFilter || undefined,
    assignee: assigneeFilter || undefined,
    ordering,
    page,
  });

  const patchTask = usePatchAnyTask();
  const bulkOp = useBulkOperateTasks(projectId);

  const canEdit =
    workspaceQuery.data?.current_user_role !== "guest" && project?.status !== "archived";
  const tasks = tasksQuery.data?.results ?? [];
  const totalCount = tasksQuery.data?.count ?? 0;
  const hasNext = Boolean(tasksQuery.data?.next);
  const hasPrev = Boolean(tasksQuery.data?.previous);
  const members = membersQuery.data?.results ?? [];
  const isOwnerOrProjectManager = Boolean(
    currentUser &&
      (project?.is_personal
        ? project.personal_owner_id === currentUser.id
        : workspaceQuery.data?.current_user_role === "owner" ||
          project?.manager?.id === currentUser.id ||
          members.some((m) => m.user.id === currentUser.id && m.role === "manager"))
  );
  const canEditTaskDetails = (reporterId?: string | null) =>
    isOwnerOrProjectManager || (currentUser != null && reporterId === currentUser.id);

  const toggleSort = (field: string) => {
    setPage(1);
    setOrdering((prev) => (prev === field ? `-${field}` : field));
  };

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const toggleAll = () => {
    if (selectedIds.length === tasks.length) {
      setSelectedIds([]);
    } else {
      setSelectedIds(tasks.map((t) => t.id));
    }
  };

  return (
    <div className="space-y-5">
      <ProjectViewNav projectId={projectId} />

      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px] max-w-sm">
          <Search className="h-4 w-4 text-muted-foreground absolute left-3 top-3" />
          <Input
            aria-label="Search tasks"
            placeholder="Search tasks..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            className="pl-9"
          />
        </div>
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="h-10 rounded-md border border-border bg-background px-3 text-sm"
        >
          <option value="">All statuses</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {TASK_STATUS_LABELS[s]}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by priority"
          value={priorityFilter}
          onChange={(e) => {
            setPriorityFilter(e.target.value);
            setPage(1);
          }}
          className="h-10 rounded-md border border-border bg-background px-3 text-sm"
        >
          <option value="">All priorities</option>
          {PRIORITIES.map((p) => (
            <option key={p} value={p}>
              {TASK_PRIORITY_LABELS[p]}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by assignee"
          value={assigneeFilter}
          onChange={(e) => {
            setAssigneeFilter(e.target.value);
            setPage(1);
          }}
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

      {canEdit && selectedIds.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-primary/40 bg-primary/5 px-4 py-2 text-sm">
          <span className="font-medium">{selectedIds.length} selected</span>
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Bulk target status"
              value={bulkStatus}
              onChange={(e) => setBulkStatus(e.target.value as TaskStatus)}
              className="h-8 rounded-md border border-border bg-background px-2 text-xs"
            >
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {TASK_STATUS_LABELS[s]}
                </option>
              ))}
            </select>
            <Button
              size="sm"
              disabled={bulkOp.isPending}
              onClick={async () => {
                await bulkOp.mutateAsync({
                  task_ids: selectedIds,
                  action: "update",
                  status: bulkStatus,
                });
                setSelectedIds([]);
              }}
            >
              Apply status
            </Button>
            <Button
              size="sm"
              variant="destructive"
              disabled={bulkOp.isPending}
              onClick={async () => {
                await bulkOp.mutateAsync({ task_ids: selectedIds, action: "delete" });
                setSelectedIds([]);
              }}
            >
              <Trash2 className="h-3.5 w-3.5 mr-1" />
              Delete
            </Button>
          </div>
        </div>
      )}

      {(patchTask.isError || bulkOp.isError) && (
        <Alert variant="destructive">
          {extractApiError(patchTask.error || bulkOp.error)}
        </Alert>
      )}

      <div className="rounded-lg border border-border overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-muted/50 border-b border-border text-left">
            <tr>
              {canEdit && (
                <th className="p-3 w-10">
                  <input
                    type="checkbox"
                    aria-label="Select all tasks"
                    checked={tasks.length > 0 && selectedIds.length === tasks.length}
                    onChange={toggleAll}
                  />
                </th>
              )}
              <th className="p-3 font-medium">
                <button
                  type="button"
                  onClick={() => toggleSort("title")}
                  className="inline-flex items-center gap-1 hover:text-primary"
                >
                  Title <ArrowUpDown className="h-3.5 w-3.5" />
                </button>
              </th>
              <th className="p-3 font-medium">
                <button
                  type="button"
                  onClick={() => toggleSort("status")}
                  className="inline-flex items-center gap-1 hover:text-primary"
                >
                  Status <ArrowUpDown className="h-3.5 w-3.5" />
                </button>
              </th>
              <th className="p-3 font-medium">
                <button
                  type="button"
                  onClick={() => toggleSort("priority")}
                  className="inline-flex items-center gap-1 hover:text-primary"
                >
                  Priority <ArrowUpDown className="h-3.5 w-3.5" />
                </button>
              </th>
              <th className="p-3 font-medium">Assignees</th>
              <th className="p-3 font-medium">
                <button
                  type="button"
                  onClick={() => toggleSort("due_date")}
                  className="inline-flex items-center gap-1 hover:text-primary"
                >
                  Due Date <ArrowUpDown className="h-3.5 w-3.5" />
                </button>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {tasksQuery.isLoading ? (
              <tr>
                <td colSpan={6} className="p-6 text-center text-muted-foreground">
                  Loading tasks...
                </td>
              </tr>
            ) : tasks.length === 0 ? (
              <tr>
                <td colSpan={6} className="p-8 text-center text-muted-foreground">
                  No tasks match the current filters.
                </td>
              </tr>
            ) : (
              tasks.map((task) => (
                <tr key={task.id} className="hover:bg-muted/20">
                  {canEdit && (
                    <td className="p-3">
                      <input
                        type="checkbox"
                        aria-label={`Select ${task.title}`}
                        checked={selectedIds.includes(task.id)}
                        onChange={() => toggleSelect(task.id)}
                      />
                    </td>
                  )}
                  <td className="p-3 font-medium">
                    <Link to={`/tasks/${task.id}`} className="hover:text-primary hover:underline">
                      {task.title}
                    </Link>
                  </td>
                  <td className="p-3">
                    <select
                      aria-label={`Status for ${task.title}`}
                      value={task.status}
                      disabled={!canEdit || patchTask.isPending}
                      onChange={(e) =>
                        patchTask.mutate({
                          taskId: task.id,
                          payload: { status: e.target.value as TaskStatus },
                        })
                      }
                      className="h-8 rounded border border-border bg-background px-2 text-xs"
                    >
                      {STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {TASK_STATUS_LABELS[s]}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="p-3">
                    <select
                      aria-label={`Priority for ${task.title}`}
                      value={task.priority}
                      disabled={
                        !canEdit || !canEditTaskDetails(task.reporter?.id) || patchTask.isPending
                      }
                      onChange={(e) =>
                        patchTask.mutate({
                          taskId: task.id,
                          payload: { priority: e.target.value as TaskPriority },
                        })
                      }
                      className="h-8 rounded border border-border bg-background px-2 text-xs disabled:opacity-50"
                    >
                      {PRIORITIES.map((p) => (
                        <option key={p} value={p}>
                          {TASK_PRIORITY_LABELS[p]}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="p-3 text-xs text-muted-foreground">
                    {task.assignees.length > 0
                      ? task.assignees.map((a) => a.full_name || a.email).join(", ")
                      : "Unassigned"}
                  </td>
                  <td className="p-3">
                    <input
                      aria-label={`Due date for ${task.title}`}
                      type="date"
                      value={task.due_date ?? ""}
                      disabled={
                        !canEdit || !canEditTaskDetails(task.reporter?.id) || patchTask.isPending
                      }
                      onChange={(e) =>
                        patchTask.mutate({
                          taskId: task.id,
                          payload: { due_date: e.target.value || null },
                        })
                      }
                      className="h-8 rounded border border-border bg-background px-2 text-xs disabled:opacity-50"
                    />
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="flex items-center justify-between text-sm text-muted-foreground">
        <span>
          Total: {totalCount} {totalCount === 1 ? "task" : "tasks"} (Page {page})
        </span>
        <div className="flex gap-2">
          <Button
            size="sm"
            variant="outline"
            disabled={!hasPrev}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
          >
            <ChevronLeft className="h-4 w-4 mr-1" />
            Previous
          </Button>
          <Button
            size="sm"
            variant="outline"
            disabled={!hasNext}
            onClick={() => setPage((p) => p + 1)}
          >
            Next
            <ChevronRight className="h-4 w-4 ml-1" />
          </Button>
        </div>
      </div>
    </div>
  );
}
