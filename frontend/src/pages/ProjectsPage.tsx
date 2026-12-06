import { zodResolver } from "@hookform/resolvers/zod";
import { Calendar, FolderKanban, Plus, Search, Users } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useCreateProject, useWorkspaceProjects } from "@/features/projects/api";
import { projectFormSchema, type ProjectFormValues } from "@/features/projects/schemas";
import { useWorkspace, useWorkspaceMembers } from "@/features/workspaces/api";
import { extractApiError } from "@/lib/api";
import { useWorkspaceStore } from "@/stores/workspaceStore";
import {
  PROJECT_PRIORITY_LABELS,
  PROJECT_STATUS_LABELS,
  type ProjectPriority,
  type ProjectStatus,
} from "@/types/project";

const STATUS_OPTIONS: ProjectStatus[] = ["planning", "active", "on_hold", "completed", "archived"];
const PRIORITY_OPTIONS: ProjectPriority[] = ["low", "medium", "high", "urgent"];

export function ProjectsPage() {
  const activeWorkspaceId = useWorkspaceStore((s) => s.activeWorkspaceId);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [priorityFilter, setPriorityFilter] = useState<string>("");
  const [showCreate, setShowCreate] = useState(false);

  const workspaceQuery = useWorkspace(activeWorkspaceId);
  const workspace = workspaceQuery.data;
  const canCreate =
    workspace?.current_user_role === "owner" ||
    workspace?.current_user_role === "admin" ||
    workspace?.current_user_role === "project_manager";

  const membersQuery = useWorkspaceMembers(activeWorkspaceId ?? undefined);
  const projectsQuery = useWorkspaceProjects(activeWorkspaceId, {
    search: search || undefined,
    status: statusFilter || undefined,
    priority: priorityFilter || undefined,
    include_archived: statusFilter === "archived",
  });
  const createProject = useCreateProject(activeWorkspaceId ?? "");

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ProjectFormValues>({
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

  if (!activeWorkspaceId) {
    return (
      <Card className="max-w-xl">
        <CardHeader>
          <CardTitle>No workspace selected</CardTitle>
          <CardDescription>
            Create or select a workspace before managing projects.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Link to="/workspaces">
            <Button>Go to Workspaces</Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  const onCreateSubmit = async (values: ProjectFormValues) => {
    try {
      await createProject.mutateAsync({
        name: values.name,
        key: values.key || undefined,
        description: values.description || "",
        status: values.status,
        priority: values.priority,
        manager_id: values.manager_id || null,
        start_date: values.start_date || null,
        deadline: values.deadline || null,
      });
      reset();
      setShowCreate(false);
    } catch {
      // handled by mutation error state
    }
  };

  const projects = projectsQuery.data?.results ?? [];
  const members = membersQuery.data?.results ?? [];

  return (
    <div className="max-w-5xl space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Projects</h1>
          <p className="text-muted-foreground">
            {workspace ? `Projects in ${workspace.name}` : "Workspace projects"}
          </p>
        </div>
        {canCreate && !workspace?.is_archived && (
          <Button onClick={() => setShowCreate((v) => !v)}>
            <Plus className="h-4 w-4 mr-2" />
            New project
          </Button>
        )}
      </div>

      {showCreate && (
        <Card>
          <CardHeader>
            <CardTitle>Create project</CardTitle>
            <CardDescription>Set project details, priority, and timeline.</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit(onCreateSubmit)} className="space-y-4" noValidate>
              {createProject.isError && (
                <Alert variant="destructive">{extractApiError(createProject.error)}</Alert>
              )}

              <div className="grid sm:grid-cols-3 gap-4">
                <div className="sm:col-span-2 space-y-2">
                  <Label htmlFor="proj-name">Project name</Label>
                  <Input id="proj-name" placeholder="Web Platform Revamp" {...register("name")} />
                  {errors.name && <p className="text-xs text-red-600">{errors.name.message}</p>}
                </div>
                <div className="space-y-2">
                  <Label htmlFor="proj-key">Key (optional)</Label>
                  <Input id="proj-key" placeholder="WEB" {...register("key")} />
                </div>
              </div>

              <div className="space-y-2">
                <Label htmlFor="proj-description">Description</Label>
                <Input
                  id="proj-description"
                  placeholder="Goals, deliverables, and scope"
                  {...register("description")}
                />
              </div>

              <div className="grid sm:grid-cols-3 gap-4">
                <div className="space-y-2">
                  <Label htmlFor="proj-status">Status</Label>
                  <select
                    id="proj-status"
                    {...register("status")}
                    className="flex h-10 w-full rounded-md border border-border bg-background px-3 text-sm"
                  >
                    {STATUS_OPTIONS.filter((s) => s !== "archived").map((s) => (
                      <option key={s} value={s}>
                        {PROJECT_STATUS_LABELS[s]}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="proj-priority">Priority</Label>
                  <select
                    id="proj-priority"
                    {...register("priority")}
                    className="flex h-10 w-full rounded-md border border-border bg-background px-3 text-sm"
                  >
                    {PRIORITY_OPTIONS.map((p) => (
                      <option key={p} value={p}>
                        {PROJECT_PRIORITY_LABELS[p]}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="proj-manager">Project manager</Label>
                  <select
                    id="proj-manager"
                    {...register("manager_id")}
                    className="flex h-10 w-full rounded-md border border-border bg-background px-3 text-sm"
                  >
                    <option value="">Default (You)</option>
                    {members.map((m) => (
                      <option key={m.user.id} value={m.user.id}>
                        {m.user.full_name || m.user.email}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid sm:grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label htmlFor="proj-start">Start date</Label>
                  <Input id="proj-start" type="date" {...register("start_date")} />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="proj-deadline">Deadline</Label>
                  <Input id="proj-deadline" type="date" {...register("deadline")} />
                  {errors.deadline && (
                    <p className="text-xs text-red-600">{errors.deadline.message}</p>
                  )}
                </div>
              </div>

              <div className="flex gap-2">
                <Button type="submit" disabled={createProject.isPending}>
                  {createProject.isPending ? "Creating..." : "Create project"}
                </Button>
                <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>
                  Cancel
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1 max-w-sm">
          <Search className="h-4 w-4 text-muted-foreground absolute left-3 top-3" />
          <Input
            aria-label="Search projects"
            placeholder="Search projects..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="h-10 rounded-md border border-border bg-background px-3 text-sm"
        >
          <option value="">All active statuses</option>
          {STATUS_OPTIONS.map((s) => (
            <option key={s} value={s}>
              {PROJECT_STATUS_LABELS[s]}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by priority"
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
          className="h-10 rounded-md border border-border bg-background px-3 text-sm"
        >
          <option value="">All priorities</option>
          {PRIORITY_OPTIONS.map((p) => (
            <option key={p} value={p}>
              {PROJECT_PRIORITY_LABELS[p]}
            </option>
          ))}
        </select>
      </div>

      {projectsQuery.isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2">
          {[1, 2].map((n) => (
            <div key={n} className="h-44 rounded-lg border border-border bg-muted/40 animate-pulse" />
          ))}
        </div>
      ) : projectsQuery.isError ? (
        <Alert variant="destructive">{extractApiError(projectsQuery.error)}</Alert>
      ) : projects.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center space-y-3">
            <FolderKanban className="h-8 w-8 text-muted-foreground mx-auto" />
            <p className="font-medium">No projects found</p>
            <p className="text-sm text-muted-foreground">
              Create your first project to organize tasks, milestones, and team members.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {projects.map((project) => (
            <Link key={project.id} to={`/projects/${project.id}`} className="block">
              <Card className="h-full transition-colors hover:border-primary/60">
                <CardHeader>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="text-xs font-mono text-muted-foreground">
                        {project.key}
                      </span>
                      <CardTitle className="text-lg">{project.name}</CardTitle>
                    </div>
                    <span className="rounded-full bg-muted px-2.5 py-0.5 text-xs font-medium">
                      {PROJECT_STATUS_LABELS[project.status]}
                    </span>
                  </div>
                  {project.description && (
                    <CardDescription className="line-clamp-2">
                      {project.description}
                    </CardDescription>
                  )}
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="space-y-1">
                    <div className="flex justify-between text-xs text-muted-foreground">
                      <span>Progress</span>
                      <span>{project.progress}%</span>
                    </div>
                    <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
                      <div
                        className="h-full bg-primary transition-all"
                        style={{ width: `${project.progress}%` }}
                      />
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground pt-1">
                    <span className="font-medium">
                      Priority: {PROJECT_PRIORITY_LABELS[project.priority]}
                    </span>
                    <div className="flex items-center gap-3">
                      <span className="inline-flex items-center gap-1">
                        <Users className="h-3.5 w-3.5" />
                        {project.member_count}
                      </span>
                      {project.deadline && (
                        <span className="inline-flex items-center gap-1">
                          <Calendar className="h-3.5 w-3.5" />
                          {project.deadline}
                        </span>
                      )}
                    </div>
                  </div>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
