import { FolderLock, Plus } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { usePersonalAnalytics } from "@/features/analytics/api";
import { useCreatePersonalProject, usePersonalProjects } from "@/features/projects/api";
import { extractApiError } from "@/lib/api";
import { PROJECT_PRIORITY_LABELS, PROJECT_STATUS_LABELS, type ProjectPriority } from "@/types/project";

export function PersonalProjectsPage() {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState<ProjectPriority>("medium");

  const projectsQuery = usePersonalProjects();
  const analyticsQuery = usePersonalAnalytics();
  const createPersonal = useCreatePersonalProject();

  const projects = projectsQuery.data?.results ?? [];
  const summary = analyticsQuery.data?.summary;

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    try {
      await createPersonal.mutateAsync({ name, description, priority });
      setName("");
      setDescription("");
    } catch {
      // handled by mutation error state
    }
  };

  return (
    <div className="max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          <FolderLock className="h-6 w-6 text-primary" />
          Personal Workspace
        </h1>
        <p className="text-muted-foreground">
          Private personal projects and tasks completely isolated from your team workspaces.
        </p>
      </div>

      {summary && (
        <div className="grid gap-4 sm:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Personal projects</CardDescription>
              <CardTitle className="text-2xl">{summary.total_projects}</CardTitle>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Personal tasks</CardDescription>
              <CardTitle className="text-2xl">{summary.total_tasks}</CardTitle>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Completed</CardDescription>
              <CardTitle className="text-2xl">{summary.completed_tasks}</CardTitle>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Weekly rate</CardDescription>
              <CardTitle className="text-2xl">{summary.weekly_completion_rate}%</CardTitle>
            </CardHeader>
          </Card>
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Create personal project</CardTitle>
          <CardDescription>Only visible to you—never shared with workspace teammates.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreate} className="space-y-3">
            {createPersonal.isError && (
              <Alert variant="destructive">{extractApiError(createPersonal.error)}</Alert>
            )}
            <div className="grid sm:grid-cols-3 gap-3">
              <div className="sm:col-span-2 space-y-1">
                <Label htmlFor="personal-proj-name">Project name</Label>
                <Input
                  id="personal-proj-name"
                  placeholder="Personal Goals / Portfolio"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="personal-proj-priority">Priority</Label>
                <select
                  id="personal-proj-priority"
                  value={priority}
                  onChange={(e) => setPriority(e.target.value as ProjectPriority)}
                  className="flex h-10 w-full rounded-md border border-border bg-background px-3 text-sm"
                >
                  {(["low", "medium", "high", "urgent"] as ProjectPriority[]).map((p) => (
                    <option key={p} value={p}>
                      {PROJECT_PRIORITY_LABELS[p]}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <Input
              aria-label="Personal project description"
              placeholder="Optional description..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
            <Button type="submit" disabled={!name.trim() || createPersonal.isPending}>
              <Plus className="h-4 w-4 mr-1.5" />
              {createPersonal.isPending ? "Creating..." : "Create personal project"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="grid gap-4 sm:grid-cols-2">
        {projects.length === 0 ? (
          <Card className="sm:col-span-2">
            <CardContent className="py-10 text-center text-sm text-muted-foreground">
              No personal projects yet. Create one above to manage personal tasks privately.
            </CardContent>
          </Card>
        ) : (
          projects.map((p) => (
            <Card key={p.id}>
              <CardHeader>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-xs font-mono text-muted-foreground">{p.key}</span>
                    <CardTitle className="text-lg">{p.name}</CardTitle>
                  </div>
                  <span className="rounded-full bg-muted px-2.5 py-0.5 text-xs font-medium">
                    {PROJECT_STATUS_LABELS[p.status]}
                  </span>
                </div>
                {p.description && <CardDescription>{p.description}</CardDescription>}
              </CardHeader>
              <CardContent className="flex flex-wrap gap-2">
                <Link to={`/projects/${p.id}/board`}>
                  <Button size="sm">Kanban</Button>
                </Link>
                <Link to={`/projects/${p.id}/list`}>
                  <Button size="sm" variant="outline">
                    List
                  </Button>
                </Link>
                <Link to={`/projects/${p.id}`}>
                  <Button size="sm" variant="ghost">
                    Overview
                  </Button>
                </Link>
              </CardContent>
            </Card>
          ))
        )}
      </div>
    </div>
  );
}
