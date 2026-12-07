import {
  ArrowLeft,
  CheckCircle2,
  Clock,
  Copy,
  Link2,
  MessageSquare,
  Paperclip,
  Plus,
  Tag,
  Trash2,
} from "lucide-react";
import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label as FormLabel } from "@/components/ui/label";
import {
  useCreateComment,
  useDeleteAttachment,
  useDeleteComment,
  useTaskAttachments,
  useTaskComments,
  useUploadAttachment,
} from "@/features/collaboration/api";
import { useProject, useProjectMembers } from "@/features/projects/api";
import {
  useAddTaskDependency,
  useCreateTask,
  useCreateWorkspaceLabel,
  useDeleteTask,
  useDeleteTimeEntry,
  useDuplicateTask,
  useLogTimeEntry,
  useProjectTasks,
  useRemoveTaskDependency,
  useTask,
  useTaskActivity,
  useTaskTimeEntries,
  useUpdateTask,
  useWorkspaceLabels,
} from "@/features/tasks/api";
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

export function TaskDetailPage() {
  const { taskId = "" } = useParams();
  const navigate = useNavigate();
  const currentUser = useAuthStore((s) => s.user);

  const taskQuery = useTask(taskId);
  const task = taskQuery.data;
  const projectQuery = useProject(task?.project_id);
  const project = projectQuery.data;
  const workspaceQuery = useWorkspace(project?.workspace_id);
  const workspace = workspaceQuery.data;
  const projectMembersQuery = useProjectMembers(task?.project_id);
  const labelsQuery = useWorkspaceLabels(project?.workspace_id);
  const projectTasksQuery = useProjectTasks(task?.project_id);
  const subtasksQuery = useProjectTasks(task?.project_id, { parent_task: taskId });
  const timeEntriesQuery = useTaskTimeEntries(taskId);
  const commentsQuery = useTaskComments(taskId);
  const attachmentsQuery = useTaskAttachments(taskId);
  const activityQuery = useTaskActivity(taskId);

  const createComment = useCreateComment(taskId);
  const deleteComment = useDeleteComment(taskId);
  const uploadAttachment = useUploadAttachment(taskId);
  const deleteAttachment = useDeleteAttachment(taskId);

  const updateTask = useUpdateTask(taskId);
  const deleteTask = useDeleteTask(taskId);
  const duplicateTask = useDuplicateTask(taskId);
  const createSubtask = useCreateTask(task?.project_id ?? "");
  const addDependency = useAddTaskDependency(taskId);
  const removeDependency = useRemoveTaskDependency(taskId);
  const logTime = useLogTimeEntry(taskId);
  const deleteTimeEntry = useDeleteTimeEntry(taskId);
  const createLabel = useCreateWorkspaceLabel(project?.workspace_id ?? "");

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [status, setStatus] = useState<TaskStatus>("todo");
  const [priority, setPriority] = useState<TaskPriority>("medium");
  const [startDate, setStartDate] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [estimatedHours, setEstimatedHours] = useState("");
  const [assigneeIds, setAssigneeIds] = useState<string[]>([]);
  const [labelIds, setLabelIds] = useState<string[]>([]);

  const [subtaskTitle, setSubtaskTitle] = useState("");
  const [depTaskId, setDepTaskId] = useState("");
  const [logHours, setLogHours] = useState("");
  const [logNote, setLogNote] = useState("");
  const [newLabelName, setNewLabelName] = useState("");
  const [commentBody, setCommentBody] = useState("");

  useEffect(() => {
    if (task) {
      setTitle(task.title);
      setDescription(task.description);
      setStatus(task.status);
      setPriority(task.priority);
      setStartDate(task.start_date ?? "");
      setDueDate(task.due_date ?? "");
      setEstimatedHours(task.estimated_hours ?? "");
      setAssigneeIds(task.assignees.map((a) => a.id));
      setLabelIds(task.labels.map((l) => l.id));
    }
  }, [task]);

  if (taskQuery.isLoading) {
    return <div className="h-48 rounded-lg bg-muted/40 animate-pulse" />;
  }
  if (taskQuery.isError || !task) {
    return <Alert variant="destructive">{extractApiError(taskQuery.error)}</Alert>;
  }

  const members = projectMembersQuery.data?.results ?? [];
  const canUpdateStatus = project?.is_personal
    ? project.personal_owner_id === currentUser?.id
    : workspace?.current_user_role !== "guest";
  const isProjectManager = Boolean(
    currentUser &&
      (project?.manager?.id === currentUser.id ||
        members.some((m) => m.user.id === currentUser.id && m.role === "manager"))
  );
  const canEditDetails = Boolean(
    currentUser &&
      (project?.is_personal
        ? project.personal_owner_id === currentUser.id
        : task.reporter?.id === currentUser.id ||
          workspace?.current_user_role === "owner" ||
          isProjectManager)
  );
  const canEdit = canUpdateStatus;
  const isCurrentUserAssigned = Boolean(
    currentUser && task.assignees.some((a) => a.id === currentUser.id)
  );
  const labels = labelsQuery.data ?? [];
  const subtasks = subtasksQuery.data?.results ?? [];
  const timeEntries = timeEntriesQuery.data?.results ?? [];
  const activity = activityQuery.data?.results ?? [];
  const existingDepIds = new Set(task.dependencies.map((d) => d.depends_on_id));
  const candidateDeps = (projectTasksQuery.data?.results ?? []).filter(
    (t) => t.id !== task.id && !existingDepIds.has(t.id)
  );

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    try {
      if (!canEditDetails) {
        await updateTask.mutateAsync({ status });
        return;
      }
      await updateTask.mutateAsync({
        title,
        description,
        status,
        priority,
        start_date: startDate || null,
        due_date: dueDate || null,
        estimated_hours: estimatedHours || null,
        assignee_ids: assigneeIds,
        label_ids: labelIds,
      });
    } catch {
      // surfaced via mutation error state
    }
  };

  const toggleId = (list: string[], id: string, setter: (v: string[]) => void) => {
    setter(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  };

  return (
    <div className="max-w-4xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to={`/projects/${task.project_id}`}
          className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to {project?.name ?? "project"}
        </Link>
        {canEdit && (
          <div className="flex flex-wrap gap-2">
            {task.status !== "done" ? (
              <Button
                size="sm"
                disabled={updateTask.isPending}
                onClick={() => updateTask.mutate({ status: "done" })}
              >
                <CheckCircle2 className="h-3.5 w-3.5 mr-1.5" />
                Mark Complete
              </Button>
            ) : (
              <Button
                size="sm"
                variant="outline"
                disabled={updateTask.isPending}
                onClick={() => updateTask.mutate({ status: "in_progress" })}
              >
                Reopen
              </Button>
            )}
            <Button
              size="sm"
              variant="outline"
              disabled={duplicateTask.isPending}
              onClick={async () => {
                const copy = await duplicateTask.mutateAsync();
                navigate(`/tasks/${copy.id}`);
              }}
            >
              <Copy className="h-3.5 w-3.5 mr-1.5" />
              Duplicate
            </Button>
            <Button
              size="sm"
              variant="destructive"
              disabled={deleteTask.isPending}
              onClick={async () => {
                await deleteTask.mutateAsync();
                navigate(`/projects/${task.project_id}`, { replace: true });
              }}
            >
              <Trash2 className="h-3.5 w-3.5 mr-1.5" />
              Delete
            </Button>
          </div>
        )}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>{task.title}</CardTitle>
          <CardDescription>
            Reporter: {task.reporter?.full_name || task.reporter?.email || "Unknown"} · Logged{" "}
            {task.actual_hours}h{task.estimated_hours ? ` / ${task.estimated_hours}h est.` : ""}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSave} className="space-y-4">
            {updateTask.isError && (
              <Alert variant="destructive">{extractApiError(updateTask.error)}</Alert>
            )}
            {updateTask.isSuccess && <Alert variant="success">Task saved.</Alert>}

            <div className="space-y-2">
              <FormLabel htmlFor="task-title">Title</FormLabel>
              <Input
                id="task-title"
                value={title}
                disabled={!canEditDetails}
                onChange={(e) => setTitle(e.target.value)}
              />
            </div>

            <div className="space-y-2">
              <FormLabel htmlFor="task-desc">Description</FormLabel>
              <textarea
                id="task-desc"
                rows={4}
                disabled={!canEditDetails}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="flex w-full rounded-md border border-border bg-background px-3 py-2 text-sm disabled:opacity-50"
              />
            </div>

            <div className="grid sm:grid-cols-4 gap-3">
              <div className="space-y-1">
                <FormLabel htmlFor="task-status">Status</FormLabel>
                <select
                  id="task-status"
                  disabled={!canUpdateStatus}
                  value={status}
                  onChange={(e) => setStatus(e.target.value as TaskStatus)}
                  className="flex h-10 w-full rounded-md border border-border bg-background px-3 text-sm"
                >
                  {STATUSES.map((s) => (
                    <option key={s} value={s}>
                      {TASK_STATUS_LABELS[s]}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1">
                <FormLabel htmlFor="task-priority">Priority</FormLabel>
                <select
                  id="task-priority"
                  disabled={!canEditDetails}
                  value={priority}
                  onChange={(e) => setPriority(e.target.value as TaskPriority)}
                  className="flex h-10 w-full rounded-md border border-border bg-background px-3 text-sm disabled:opacity-50"
                >
                  {PRIORITIES.map((p) => (
                    <option key={p} value={p}>
                      {TASK_PRIORITY_LABELS[p]}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1">
                <FormLabel htmlFor="task-start">Start date</FormLabel>
                <Input
                  id="task-start"
                  type="date"
                  disabled={!canEditDetails}
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <FormLabel htmlFor="task-due">Due date</FormLabel>
                <Input
                  id="task-due"
                  type="date"
                  disabled={!canEditDetails}
                  value={dueDate}
                  onChange={(e) => setDueDate(e.target.value)}
                />
              </div>
            </div>

            <div className="grid sm:grid-cols-2 gap-4">
              <div className="space-y-2">
                <FormLabel htmlFor="task-est">Estimated hours</FormLabel>
                <Input
                  id="task-est"
                  type="number"
                  step="0.25"
                  min="0"
                  disabled={!canEditDetails}
                  value={estimatedHours}
                  onChange={(e) => setEstimatedHours(e.target.value)}
                />
              </div>
              <div className="space-y-2">
                <FormLabel>Assignees (Project Team)</FormLabel>
                <div className="flex flex-wrap gap-2">
                  {members.length === 0 ? (
                    <span className="text-xs text-muted-foreground">
                      Add team members to the project to assign tasks.
                    </span>
                  ) : (
                    members.map((m) => {
                      const checked = assigneeIds.includes(m.user.id);
                      const lockedSelf =
                        isCurrentUserAssigned && m.user.id === currentUser?.id && checked;
                      return (
                        <button
                          key={m.user.id}
                          type="button"
                          disabled={!canEditDetails || lockedSelf}
                          title={
                            lockedSelf
                              ? "You cannot remove yourself from an assigned task. Leave the project to be unassigned."
                              : undefined
                          }
                          onClick={() => toggleId(assigneeIds, m.user.id, setAssigneeIds)}
                          className={`rounded-full px-2.5 py-1 text-xs border transition-colors disabled:opacity-60 ${
                            checked
                              ? "border-primary bg-primary text-primary-foreground"
                              : "border-border bg-background text-muted-foreground"
                          }`}
                        >
                          {m.user.full_name || m.user.email}
                        </button>
                      );
                    })
                  )}
                </div>
              </div>
            </div>

            <div className="space-y-2">
              <FormLabel className="inline-flex items-center gap-1">
                <Tag className="h-3.5 w-3.5" />
                Labels
              </FormLabel>
              <div className="flex flex-wrap items-center gap-2">
                {labels.map((lbl) => {
                  const selected = labelIds.includes(lbl.id);
                  return (
                    <button
                      key={lbl.id}
                      type="button"
                      disabled={!canEditDetails}
                      onClick={() => toggleId(labelIds, lbl.id, setLabelIds)}
                      className={`rounded-full px-2.5 py-1 text-xs border disabled:opacity-60 ${
                        selected ? "border-primary font-semibold" : "border-border opacity-70"
                      }`}
                    >
                      {lbl.name}
                    </button>
                  );
                })}
                {canEditDetails && (
                  <div className="flex items-center gap-1">
                    <Input
                      aria-label="New label name"
                      placeholder="New label..."
                      value={newLabelName}
                      onChange={(e) => setNewLabelName(e.target.value)}
                      className="h-7 w-32 text-xs"
                    />
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={!newLabelName.trim() || createLabel.isPending}
                      onClick={async () => {
                        const created = await createLabel.mutateAsync({ name: newLabelName });
                        setLabelIds((prev) => [...prev, created.id]);
                        setNewLabelName("");
                      }}
                    >
                      Add
                    </Button>
                  </div>
                )}
              </div>
            </div>

            {canEditDetails ? (
              <Button type="submit" disabled={updateTask.isPending}>
                {updateTask.isPending ? "Saving..." : "Save task"}
              </Button>
            ) : canUpdateStatus ? (
              <Button type="submit" disabled={updateTask.isPending}>
                {updateTask.isPending ? "Updating..." : "Update status"}
              </Button>
            ) : null}
          </form>
        </CardContent>
      </Card>

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Subtasks ({subtasks.length})</CardTitle>
            <CardDescription>Break this task into smaller deliverables.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {canEdit && (
              <div className="flex gap-2">
                <Input
                  aria-label="New subtask title"
                  placeholder="Add a subtask..."
                  value={subtaskTitle}
                  onChange={(e) => setSubtaskTitle(e.target.value)}
                />
                <Button
                  size="sm"
                  disabled={!subtaskTitle.trim() || createSubtask.isPending}
                  onClick={async () => {
                    await createSubtask.mutateAsync({
                      title: subtaskTitle,
                      parent_task_id: task.id,
                    });
                    setSubtaskTitle("");
                  }}
                >
                  <Plus className="h-4 w-4" />
                </Button>
              </div>
            )}
            {subtasks.length === 0 ? (
              <p className="text-sm text-muted-foreground">No subtasks yet.</p>
            ) : (
              subtasks.map((sub) => (
                <Link
                  key={sub.id}
                  to={`/tasks/${sub.id}`}
                  className="flex items-center justify-between rounded-md border border-border p-2.5 text-sm hover:border-primary/60"
                >
                  <span className="truncate">{sub.title}</span>
                  <span className="text-xs text-muted-foreground">
                    {TASK_STATUS_LABELS[sub.status]}
                  </span>
                </Link>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="inline-flex items-center gap-2">
              <Link2 className="h-4 w-4" />
              Dependencies ({task.dependencies.length})
            </CardTitle>
            <CardDescription>Tasks that must be completed first.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {addDependency.isError && (
              <Alert variant="destructive">{extractApiError(addDependency.error)}</Alert>
            )}
            {canEdit && candidateDeps.length > 0 && (
              <div className="flex gap-2">
                <select
                  aria-label="Add dependency"
                  value={depTaskId}
                  onChange={(e) => setDepTaskId(e.target.value)}
                  className="flex-1 h-9 rounded-md border border-border bg-background px-2 text-sm"
                >
                  <option value="">Select prerequisite task...</option>
                  {candidateDeps.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.title}
                    </option>
                  ))}
                </select>
                <Button
                  size="sm"
                  disabled={!depTaskId || addDependency.isPending}
                  onClick={async () => {
                    await addDependency.mutateAsync(depTaskId);
                    setDepTaskId("");
                  }}
                >
                  Add
                </Button>
              </div>
            )}
            {task.dependencies.length === 0 ? (
              <p className="text-sm text-muted-foreground">No blocking dependencies.</p>
            ) : (
              task.dependencies.map((dep) => (
                <div
                  key={dep.id}
                  className="flex items-center justify-between rounded-md border border-border p-2.5 text-sm"
                >
                  <Link to={`/tasks/${dep.depends_on_id}`} className="hover:underline truncate">
                    {dep.depends_on_title}
                  </Link>
                  {canEdit && (
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => removeDependency.mutate(dep.id)}
                    >
                      Remove
                    </Button>
                  )}
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="inline-flex items-center gap-2">
            <Clock className="h-4 w-4" />
            Time tracking ({task.actual_hours}h logged)
          </CardTitle>
          <CardDescription>Log effort spent on this task.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {canEdit && (
            <div className="flex flex-col sm:flex-row gap-2">
              <Input
                aria-label="Hours spent"
                type="number"
                step="0.25"
                min="0.01"
                placeholder="Hours (e.g. 1.5)"
                value={logHours}
                onChange={(e) => setLogHours(e.target.value)}
                className="sm:w-36"
              />
              <Input
                aria-label="Time entry note"
                placeholder="What did you work on?"
                value={logNote}
                onChange={(e) => setLogNote(e.target.value)}
                className="flex-1"
              />
              <Button
                disabled={!logHours || logTime.isPending}
                onClick={async () => {
                  await logTime.mutateAsync({ hours: logHours, note: logNote });
                  setLogHours("");
                  setLogNote("");
                }}
              >
                Log time
              </Button>
            </div>
          )}

          {timeEntries.length === 0 ? (
            <p className="text-sm text-muted-foreground">No time logged yet.</p>
          ) : (
            <div className="space-y-2">
              {timeEntries.map((entry) => (
                <div
                  key={entry.id}
                  className="flex items-center justify-between rounded-md border border-border p-2.5 text-sm"
                >
                  <div>
                    <span className="font-semibold">{entry.hours}h</span>
                    <span className="text-muted-foreground">
                      {" "}
                      by {entry.user.full_name || entry.user.email} on {entry.logged_date}
                    </span>
                    {entry.note && <p className="text-xs text-muted-foreground">{entry.note}</p>}
                  </div>
                  {canEdit && (
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => deleteTimeEntry.mutate(entry.id)}
                    >
                      Remove
                    </Button>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="inline-flex items-center gap-2">
            <Paperclip className="h-4 w-4" />
            Attachments ({attachmentsQuery.data?.count ?? 0})
          </CardTitle>
          <CardDescription>Upload documents or screenshots up to 10 MB.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {uploadAttachment.isError && (
            <Alert variant="destructive">{extractApiError(uploadAttachment.error)}</Alert>
          )}
          {canEdit && (
            <Input
              aria-label="Upload attachment"
              type="file"
              disabled={uploadAttachment.isPending}
              onChange={(e: ChangeEvent<HTMLInputElement>) => {
                const file = e.target.files?.[0];
                if (file) {
                  uploadAttachment.mutate(file);
                  e.target.value = "";
                }
              }}
            />
          )}
          {(attachmentsQuery.data?.results ?? []).length === 0 ? (
            <p className="text-sm text-muted-foreground">No attachments yet.</p>
          ) : (
            <div className="space-y-2">
              {(attachmentsQuery.data?.results ?? []).map((att) => (
                <div
                  key={att.id}
                  className="flex items-center justify-between rounded-md border border-border p-2.5 text-sm"
                >
                  <div className="min-w-0">
                    {att.file_url ? (
                      <a
                        href={att.file_url}
                        target="_blank"
                        rel="noreferrer"
                        className="font-medium text-primary hover:underline truncate block"
                      >
                        {att.original_name}
                      </a>
                    ) : (
                      <span className="font-medium">{att.original_name}</span>
                    )}
                    <span className="text-xs text-muted-foreground">
                      {(att.file_size / 1024).toFixed(1)} KB
                    </span>
                  </div>
                  {canEdit && (
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => deleteAttachment.mutate(att.id)}
                    >
                      Delete
                    </Button>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="inline-flex items-center gap-2">
            <MessageSquare className="h-4 w-4" />
            Comments ({commentsQuery.data?.count ?? 0})
          </CardTitle>
          <CardDescription>Use @email to mention workspace teammates.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {createComment.isError && (
            <Alert variant="destructive">{extractApiError(createComment.error)}</Alert>
          )}
          <div className="flex flex-col sm:flex-row gap-2">
            <Input
              aria-label="Add comment"
              placeholder="Write a comment... (e.g. @member@taskflow.local)"
              value={commentBody}
              onChange={(e) => setCommentBody(e.target.value)}
            />
            <Button
              disabled={!commentBody.trim() || createComment.isPending}
              onClick={async () => {
                await createComment.mutateAsync(commentBody);
                setCommentBody("");
              }}
            >
              Comment
            </Button>
          </div>
          {(commentsQuery.data?.results ?? []).length === 0 ? (
            <p className="text-sm text-muted-foreground">No comments yet.</p>
          ) : (
            <div className="space-y-3">
              {(commentsQuery.data?.results ?? []).map((c) => (
                <div key={c.id} className="rounded-md border border-border p-3 space-y-1 text-sm">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium">
                      {c.author?.full_name || c.author?.email || "User"}
                    </span>
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-muted-foreground">
                        {new Date(c.created_at).toLocaleString()}
                      </span>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => deleteComment.mutate(c.id)}
                      >
                        Delete
                      </Button>
                    </div>
                  </div>
                  <p className="whitespace-pre-wrap">{c.body}</p>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Activity history</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {activity.length === 0 ? (
            <p className="text-sm text-muted-foreground">No activity recorded.</p>
          ) : (
            activity.map((item) => (
              <div
                key={item.id}
                className="flex items-center justify-between text-sm border-b border-border last:border-0 py-2"
              >
                <span>
                  <strong className="font-medium">
                    {item.action === "task.completed" ? "Completed task" : item.action}
                  </strong>
                  {item.actor_name && (
                    <span className="text-muted-foreground"> by {item.actor_name}</span>
                  )}
                </span>
                <span className="text-xs text-muted-foreground">
                  {new Date(item.created_at).toLocaleString()}
                </span>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
