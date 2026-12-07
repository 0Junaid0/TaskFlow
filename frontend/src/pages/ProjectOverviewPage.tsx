import { zodResolver } from "@hookform/resolvers/zod";
import { Archive, Plus, Search, Trash2, UserPlus } from "lucide-react";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate, useParams } from "react-router-dom";

import { ProjectViewNav } from "@/components/layout/ProjectViewNav";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  useAddProjectMember,
  useArchiveProject,
  useDeleteProject,
  useProject,
  useProjectActivity,
  useProjectMembers,
  useRemoveProjectMember,
  useUpdateProject,
  useUpdateProjectMemberRole,
} from "@/features/projects/api";
import { projectFormSchema, type ProjectFormValues } from "@/features/projects/schemas";
import { useCreateTask, useProjectTasks } from "@/features/tasks/api";
import { useWorkspace, useWorkspaceMembers } from "@/features/workspaces/api";
import { extractApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import { TASK_PRIORITY_LABELS, TASK_STATUS_LABELS } from "@/types/task";
import {
  PROJECT_MEMBER_ROLE_LABELS,
  PROJECT_PRIORITY_LABELS,
  PROJECT_STATUS_LABELS,
  type ProjectMemberRole,
  type ProjectPriority,
  type ProjectStatus,
} from "@/types/project";

const STATUS_OPTIONS: ProjectStatus[] = ["planning", "active", "on_hold", "completed"];
const PRIORITY_OPTIONS: ProjectPriority[] = ["low", "medium", "high", "urgent"];
const MEMBER_ROLES: ProjectMemberRole[] = ["manager", "contributor", "viewer", "guest"];

export function ProjectOverviewPage() {
  const { projectId = "" } = useParams();
  const navigate = useNavigate();
  const currentUser = useAuthStore((s) => s.user);
  const [selectedUserId, setSelectedUserId] = useState("");
  const [selectedRole, setSelectedRole] = useState<ProjectMemberRole>("contributor");
  const [teamSearch, setTeamSearch] = useState("");
  const [confirmDeleteName, setConfirmDeleteName] = useState("");
  const [quickTaskTitle, setQuickTaskTitle] = useState("");

  const projectQuery = useProject(projectId);
  const project = projectQuery.data;
  const workspaceQuery = useWorkspace(project?.workspace_id);
  const workspace = workspaceQuery.data;
  const workspaceMembersQuery = useWorkspaceMembers(project?.workspace_id);
  const projectMembersQuery = useProjectMembers(projectId);
  const projectTasksQuery = useProjectTasks(projectId, { top_level_only: true });
  const createTask = useCreateTask(projectId);
  const activityQuery = useProjectActivity(projectId);

  const updateProject = useUpdateProject(projectId);
  const archiveProject = useArchiveProject(projectId);
  const deleteProject = useDeleteProject(projectId);
  const addMember = useAddProjectMember(projectId);
  const updateMemberRole = useUpdateProjectMemberRole(projectId);
  const removeMember = useRemoveProjectMember(projectId);

  const isOwner = workspace?.current_user_role === "owner";
  const isPlatformAdmin = currentUser?.platform_role === "platform_admin";
  const isAdmin = isOwner || workspace?.current_user_role === "admin";
  const canManage =
    isAdmin ||
    workspace?.current_user_role === "project_manager" ||
    (project?.manager?.id != null && project.manager.id === currentUser?.id);
  const canEditDetails = Boolean(
    currentUser &&
      project &&
      (project.is_personal
        ? project.personal_owner_id === currentUser.id
        : project.created_by_id === currentUser.id)
  );
  const canRemoveProtected = isOwner || isPlatformAdmin;

  const form = useForm<ProjectFormValues>({
    resolver: zodResolver(projectFormSchema),
    defaultValues: {
      name: "",
      key: "",
      description: "",
      status: "planning",
      priority: "medium",
      manager_id: "",
      start_date: "",
      deadline: "",
      progress: 0,
    },
  });

  useEffect(() => {
    if (project) {
      form.reset({
        name: project.name,
        key: project.key,
        description: project.description,
        status: project.status,
        priority: project.priority,
        manager_id: project.manager?.id ?? "",
        start_date: project.start_date ?? "",
        deadline: project.deadline ?? "",
        progress: project.progress,
      });
    }
  }, [project, form]);

  if (projectQuery.isLoading) {
    return <div className="h-48 rounded-lg bg-muted/40 animate-pulse" />;
  }

  if (projectQuery.isError || !project) {
    return <Alert variant="destructive">{extractApiError(projectQuery.error)}</Alert>;
  }

  const isArchived = project.status === "archived";
  const projectMembers = projectMembersQuery.data?.results ?? [];
  const memberUserIds = new Set(projectMembers.map((m) => m.user.id));
  if (project.manager?.id) {
    memberUserIds.add(project.manager.id);
  }
  const normalizedSearch = teamSearch.trim().toLowerCase();
  const filteredProjectMembers = normalizedSearch
    ? projectMembers.filter((pm) =>
        `${pm.user.full_name} ${pm.user.email}`.toLowerCase().includes(normalizedSearch)
      )
    : projectMembers;
  const availableWorkspaceMembers = (workspaceMembersQuery.data?.results ?? [])
    .filter((wm) => !memberUserIds.has(wm.user.id))
    .filter(
      (wm) =>
        !normalizedSearch ||
        `${wm.user.full_name} ${wm.user.email}`.toLowerCase().includes(normalizedSearch)
    );
  const allWorkspaceMembers = workspaceMembersQuery.data?.results ?? [];
  const activity = activityQuery.data?.results ?? [];

  const handleUpdate = async (values: ProjectFormValues) => {
    try {
      await updateProject.mutateAsync({
        name: values.name,
        description: values.description,
        status: values.status,
        priority: values.priority,
        manager_id: values.manager_id || null,
        start_date: values.start_date || null,
        deadline: values.deadline || null,
        progress: values.progress,
      });
    } catch {
      // surfaced via mutation error state
    }
  };

  const handleAddMember = async () => {
    if (!selectedUserId) return;
    try {
      await addMember.mutateAsync({ user_id: selectedUserId, role: selectedRole });
      setSelectedUserId("");
    } catch {
      // surfaced via mutation error state
    }
  };

  const handleDelete = async () => {
    try {
      await deleteProject.mutateAsync(confirmDeleteName);
      navigate("/projects", { replace: true });
    } catch {
      // surfaced via mutation error state
    }
  };

  return (
    <div className="max-w-4xl space-y-6">
      <ProjectViewNav projectId={projectId} />

      {isArchived && (
        <Alert>This project is archived and read-only. Restore it below to resume work.</Alert>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Tasks ({projectTasksQuery.data?.count ?? 0})</CardTitle>
          <CardDescription>
            Create tasks or open any task to manage assignees, subtasks, dependencies, and time.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {workspace?.current_user_role !== "guest" && !isArchived && (
            <div className="flex gap-2">
              <Input
                aria-label="Quick add task"
                placeholder="Add a new task title..."
                value={quickTaskTitle}
                onChange={(e) => setQuickTaskTitle(e.target.value)}
              />
              <Button
                type="button"
                disabled={!quickTaskTitle.trim() || createTask.isPending}
                onClick={async () => {
                  await createTask.mutateAsync({ title: quickTaskTitle });
                  setQuickTaskTitle("");
                }}
              >
                <Plus className="h-4 w-4 mr-1" />
                Add task
              </Button>
            </div>
          )}
          {(projectTasksQuery.data?.results ?? []).length === 0 ? (
            <p className="text-sm text-muted-foreground">No tasks in this project yet.</p>
          ) : (
            <div className="space-y-2">
              {(projectTasksQuery.data?.results ?? []).map((t) => (
                <Link
                  key={t.id}
                  to={`/tasks/${t.id}`}
                  className="flex items-center justify-between rounded-md border border-border p-3 text-sm hover:border-primary/60"
                >
                  <div className="min-w-0">
                    <p className="font-medium truncate">{t.title}</p>
                    <p className="text-xs text-muted-foreground">
                      {TASK_PRIORITY_LABELS[t.priority]}
                      {t.due_date ? ` · Due ${t.due_date}` : ""}
                      {t.subtask_count > 0 ? ` · ${t.subtask_count} subtasks` : ""}
                    </p>
                  </div>
                  <span className="rounded-full bg-muted px-2.5 py-0.5 text-xs font-medium shrink-0">
                    {TASK_STATUS_LABELS[t.status]}
                  </span>
                </Link>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Project details</CardTitle>
          <CardDescription>
            Status, priority, timeline, manager assignment, and progress.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={form.handleSubmit(handleUpdate)} className="space-y-4" noValidate>
            {updateProject.isError && (
              <Alert variant="destructive">{extractApiError(updateProject.error)}</Alert>
            )}
            {updateProject.isSuccess && <Alert variant="success">Project updated.</Alert>}

            <div className="space-y-2">
              <Label htmlFor="edit-name">Project name</Label>
              <Input
                id="edit-name"
                disabled={!canEditDetails || isArchived}
                {...form.register("name")}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="edit-desc">Description</Label>
              <textarea
                id="edit-desc"
                rows={3}
                disabled={!canEditDetails || isArchived}
                className="flex w-full rounded-md border border-border bg-background px-3 py-2 text-sm disabled:opacity-50"
                {...form.register("description")}
              />
            </div>

            <div className="grid sm:grid-cols-3 gap-4">
              <div className="space-y-2">
                <Label htmlFor="edit-status">Status</Label>
                <select
                  id="edit-status"
                  disabled={!canEditDetails || isArchived}
                  {...form.register("status")}
                  className="flex h-10 w-full rounded-md border border-border bg-background px-3 text-sm disabled:opacity-50"
                >
                  {STATUS_OPTIONS.map((s) => (
                    <option key={s} value={s}>
                      {PROJECT_STATUS_LABELS[s]}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="edit-priority">Priority</Label>
                <select
                  id="edit-priority"
                  disabled={!canEditDetails || isArchived}
                  {...form.register("priority")}
                  className="flex h-10 w-full rounded-md border border-border bg-background px-3 text-sm disabled:opacity-50"
                >
                  {PRIORITY_OPTIONS.map((p) => (
                    <option key={p} value={p}>
                      {PROJECT_PRIORITY_LABELS[p]}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="edit-manager">Project manager</Label>
                <select
                  id="edit-manager"
                  disabled={!canEditDetails || isArchived}
                  {...form.register("manager_id")}
                  className="flex h-10 w-full rounded-md border border-border bg-background px-3 text-sm disabled:opacity-50"
                >
                  <option value="">Unassigned</option>
                  {allWorkspaceMembers.map((m) => (
                    <option key={m.user.id} value={m.user.id}>
                      {m.user.full_name || m.user.email}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid sm:grid-cols-3 gap-4">
              <div className="space-y-2">
                <Label htmlFor="edit-start">Start date</Label>
                <Input
                  id="edit-start"
                  type="date"
                  disabled={!canEditDetails || isArchived}
                  {...form.register("start_date")}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="edit-deadline">Deadline</Label>
                <Input
                  id="edit-deadline"
                  type="date"
                  disabled={!canEditDetails || isArchived}
                  {...form.register("deadline")}
                />
                {form.formState.errors.deadline && (
                  <p className="text-xs text-red-600">
                    {form.formState.errors.deadline.message}
                  </p>
                )}
              </div>
              <div className="space-y-2">
                <Label htmlFor="edit-progress">Progress (%)</Label>
                <Input
                  id="edit-progress"
                  type="number"
                  min={0}
                  max={100}
                  disabled={(!canEditDetails && !canManage) || isArchived}
                  {...form.register("progress")}
                />
              </div>
            </div>

            {canEditDetails && !isArchived && (
              <Button type="submit" disabled={updateProject.isPending}>
                {updateProject.isPending ? "Saving..." : "Save changes"}
              </Button>
            )}
            {!canEditDetails && canManage && !isArchived && (
              <Button
                type="button"
                disabled={updateProject.isPending}
                onClick={() =>
                  updateProject.mutate({ progress: Number(form.getValues("progress")) })
                }
              >
                {updateProject.isPending ? "Updating..." : "Update progress"}
              </Button>
            )}
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Project team ({projectMembers.length})</CardTitle>
          <CardDescription>
            Workspace members assigned to this project. Assigned project managers are included
            automatically.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="relative">
            <Search className="h-4 w-4 text-muted-foreground absolute left-3 top-3" />
            <Input
              aria-label="Search project team"
              placeholder="Search team members or people to add..."
              value={teamSearch}
              onChange={(e) => setTeamSearch(e.target.value)}
              className="pl-9"
            />
          </div>

          {canManage && !isArchived && availableWorkspaceMembers.length > 0 && (
            <div className="flex flex-col sm:flex-row gap-2">
              <select
                aria-label="Select workspace member"
                value={selectedUserId}
                onChange={(e) => setSelectedUserId(e.target.value)}
                className="flex-1 h-10 rounded-md border border-border bg-background px-3 text-sm"
              >
                <option value="">Select workspace member...</option>
                {availableWorkspaceMembers.map((m) => (
                  <option key={m.user.id} value={m.user.id}>
                    {m.user.full_name || m.user.email} ({m.user.email})
                  </option>
                ))}
              </select>
              <select
                aria-label="Project role"
                value={selectedRole}
                onChange={(e) => setSelectedRole(e.target.value as ProjectMemberRole)}
                className="h-10 rounded-md border border-border bg-background px-3 text-sm"
              >
                {MEMBER_ROLES.map((r) => (
                  <option key={r} value={r}>
                    {PROJECT_MEMBER_ROLE_LABELS[r]}
                  </option>
                ))}
              </select>
              <Button
                type="button"
                onClick={handleAddMember}
                disabled={!selectedUserId || addMember.isPending}
              >
                <UserPlus className="h-4 w-4 mr-2" />
                Add member
              </Button>
            </div>
          )}

          {addMember.isError && (
            <Alert variant="destructive">{extractApiError(addMember.error)}</Alert>
          )}
          {updateMemberRole.isError && (
            <Alert variant="destructive">{extractApiError(updateMemberRole.error)}</Alert>
          )}
          {removeMember.isError && (
            <Alert variant="destructive">{extractApiError(removeMember.error)}</Alert>
          )}

          <div className="space-y-2">
            {filteredProjectMembers.map((pm) => {
              const isSelf = pm.user.id === currentUser?.id;
              const isProtected =
                pm.user.id === project.created_by_id ||
                pm.workspace_role === "owner" ||
                pm.workspace_role === "admin";
              const canModifyMember =
                canManage && !isArchived && (!isProtected || canRemoveProtected);

              return (
                <div
                  key={pm.id}
                  className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-md border border-border p-3 text-sm"
                >
                  <div>
                    <p className="font-medium">{pm.user.full_name || pm.user.email}</p>
                    <p className="text-xs text-muted-foreground">
                      {pm.user.email} · {PROJECT_MEMBER_ROLE_LABELS[pm.role]}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    {canModifyMember && (
                      <select
                        aria-label={`Project role for ${pm.user.email}`}
                        value={pm.role}
                        disabled={updateMemberRole.isPending}
                        onChange={(e) =>
                          updateMemberRole.mutate({
                            memberId: pm.id,
                            role: e.target.value as ProjectMemberRole,
                          })
                        }
                        className="h-8 rounded-md border border-border bg-background px-2 text-xs"
                      >
                        {MEMBER_ROLES.map((r) => (
                          <option key={r} value={r}>
                            {PROJECT_MEMBER_ROLE_LABELS[r]}
                          </option>
                        ))}
                      </select>
                    )}
                    {isSelf && !isArchived ? (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={async () => {
                          await removeMember.mutateAsync(pm.id);
                          if (!isAdmin && project.created_by_id !== currentUser?.id) {
                            navigate("/projects", { replace: true });
                          }
                        }}
                        disabled={removeMember.isPending}
                      >
                        Leave project
                      </Button>
                    ) : (
                      canModifyMember && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => removeMember.mutate(pm.id)}
                          disabled={removeMember.isPending}
                        >
                          Remove
                        </Button>
                      )
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Project activity</CardTitle>
          <CardDescription>Audit log for this project.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-2">
          {activity.length === 0 ? (
            <p className="text-sm text-muted-foreground">No recorded activity yet.</p>
          ) : (
            activity.map((item) => (
              <div
                key={item.id}
                className="flex flex-col sm:flex-row sm:items-center justify-between text-sm border-b border-border last:border-0 py-2"
              >
                <div>
                  <span className="font-medium">{item.action}</span>
                  {item.actor_name && (
                    <span className="text-muted-foreground"> by {item.actor_name}</span>
                  )}
                </div>
                <span className="text-xs text-muted-foreground">
                  {new Date(item.created_at).toLocaleString()}
                </span>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {canManage && (
        <Card className="border-red-500/40">
          <CardHeader>
            <CardTitle className="text-red-600 dark:text-red-400">Danger zone</CardTitle>
            <CardDescription>Archive or permanently delete this project.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <p className="font-medium text-sm">
                  {isArchived ? "Restore project" : "Archive project"}
                </p>
                <p className="text-xs text-muted-foreground">
                  {isArchived
                    ? "Return this project to Active status."
                    : "Archived projects are hidden from default views and read-only."}
                </p>
              </div>
              <Button
                variant="outline"
                onClick={() => archiveProject.mutate(!isArchived)}
                disabled={archiveProject.isPending}
              >
                <Archive className="h-4 w-4 mr-2" />
                {isArchived ? "Unarchive" : "Archive"}
              </Button>
            </div>

            {isAdmin && (
              <div className="border-t border-border pt-4 space-y-3">
                <div>
                  <p className="font-medium text-sm">Delete project permanently</p>
                  <p className="text-xs text-muted-foreground">
                    Type <strong>{project.name}</strong> to confirm deletion.
                  </p>
                </div>
                {deleteProject.isError && (
                  <Alert variant="destructive">{extractApiError(deleteProject.error)}</Alert>
                )}
                <div className="flex flex-col sm:flex-row gap-2">
                  <Input
                    aria-label="Confirm project name"
                    placeholder={project.name}
                    value={confirmDeleteName}
                    onChange={(e) => setConfirmDeleteName(e.target.value)}
                  />
                  <Button
                    variant="destructive"
                    disabled={confirmDeleteName !== project.name || deleteProject.isPending}
                    onClick={handleDelete}
                  >
                    <Trash2 className="h-4 w-4 mr-2" />
                    Delete project
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
