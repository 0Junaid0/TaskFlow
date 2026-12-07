import { useState } from "react";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useWorkspaceAnalytics } from "@/features/analytics/api";
import { useWorkspaceProjects } from "@/features/projects/api";
import { extractApiError } from "@/lib/api";
import { useWorkspaceStore } from "@/stores/workspaceStore";
import { TASK_PRIORITY_LABELS, TASK_STATUS_LABELS, type TaskPriority, type TaskStatus } from "@/types/task";

const PRIORITY_COLORS = ["#94a3b8", "#3b82f6", "#f59e0b", "#ef4444"];

export function AnalyticsPage() {
  const activeWorkspaceId = useWorkspaceStore((s) => s.activeWorkspaceId);
  const [selectedProjectId, setSelectedProjectId] = useState("");

  const projectsQuery = useWorkspaceProjects(activeWorkspaceId);
  const analyticsQuery = useWorkspaceAnalytics(
    activeWorkspaceId,
    selectedProjectId || undefined
  );

  if (!activeWorkspaceId) {
    return (
      <Card className="max-w-xl">
        <CardHeader>
          <CardTitle>No workspace selected</CardTitle>
          <CardDescription>Select a workspace to view analytics.</CardDescription>
        </CardHeader>
        <CardContent>
          <Link to="/workspaces">
            <Button>Go to Workspaces</Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  const data = analyticsQuery.data;
  const projects = projectsQuery.data?.results ?? [];

  const statusData = (data?.tasks_by_status ?? []).map((item) => ({
    name: TASK_STATUS_LABELS[item.status as TaskStatus] ?? item.status,
    count: item.count,
  }));

  const priorityData = (data?.tasks_by_priority ?? []).map((item) => ({
    name: TASK_PRIORITY_LABELS[item.priority as TaskPriority] ?? item.priority,
    value: item.count,
  }));

  return (
    <div className="max-w-6xl space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Analytics Dashboard</h1>
          <p className="text-muted-foreground">
            Real-time workspace productivity, project progress, and team workload metrics.
          </p>
        </div>

        <select
          aria-label="Filter analytics by project"
          value={selectedProjectId}
          onChange={(e) => setSelectedProjectId(e.target.value)}
          className="h-10 rounded-md border border-border bg-background px-3 text-sm"
        >
          <option value="">All projects in workspace</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              [{p.key}] {p.name}
            </option>
          ))}
        </select>
      </div>

      {analyticsQuery.isError && (
        <Alert variant="destructive">{extractApiError(analyticsQuery.error)}</Alert>
      )}

      {analyticsQuery.isLoading || !data ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="h-28 rounded-lg bg-muted/40 animate-pulse" />
          ))}
        </div>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Projects</CardDescription>
                <CardTitle className="text-3xl">{data.summary.total_projects}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                {data.summary.active_projects} active · {data.summary.completed_projects} completed
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Tasks</CardDescription>
                <CardTitle className="text-3xl">{data.summary.total_tasks}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                {data.summary.completed_tasks} completed · {data.summary.assigned_tasks} assigned
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Overdue tasks</CardDescription>
                <CardTitle className="text-3xl text-red-600 dark:text-red-400">
                  {data.summary.overdue_tasks}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Assigned to you: {data.summary.my_assigned_tasks}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Weekly completion rate</CardDescription>
                <CardTitle className="text-3xl">
                  {data.summary.weekly_completion_rate}%
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                {data.summary.completed_last_7_days} completed in last 7 days
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Tasks by status</CardTitle>
                <CardDescription>Distribution across workflow stages.</CardDescription>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={statusData}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Tasks by priority</CardTitle>
                <CardDescription>Priority breakdown across tasks.</CardDescription>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={priorityData}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      outerRadius={80}
                      label
                    >
                      {priorityData.map((_, idx) => (
                        <Cell key={idx} fill={PRIORITY_COLORS[idx % PRIORITY_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>7-day completion trend</CardTitle>
                <CardDescription>Tasks marked Done per day.</CardDescription>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.weekly_trend}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} />
                    <Tooltip />
                    <Bar dataKey="completed" fill="#10b981" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Team workload</CardTitle>
                <CardDescription>Assigned, in-progress, completed, and overdue tasks per member.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2">
                {data.team_workload.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No members in workspace.</p>
                ) : (
                  data.team_workload.map((m) => (
                    <div
                      key={m.user_id}
                      className="flex items-center justify-between rounded-md border border-border p-2.5 text-sm"
                    >
                      <div className="min-w-0">
                        <p className="font-medium truncate">{m.name}</p>
                        <p className="text-xs text-muted-foreground">{m.email}</p>
                      </div>
                      <div className="flex items-center gap-3 text-xs shrink-0">
                        <span>{m.assigned_total} total</span>
                        <span className="text-blue-600 dark:text-blue-400">
                          {m.in_progress} active
                        </span>
                        <span className="text-emerald-600 dark:text-emerald-400">
                          {m.completed} done
                        </span>
                        {m.overdue > 0 && (
                          <span className="text-red-600 dark:text-red-400 font-semibold">
                            {m.overdue} overdue
                          </span>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Project progress</CardTitle>
              <CardDescription>Completion status across workspace projects.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {data.project_progress.length === 0 ? (
                <p className="text-sm text-muted-foreground">No projects in this workspace yet.</p>
              ) : (
                data.project_progress.map((p) => (
                  <div key={p.id} className="space-y-1">
                    <div className="flex items-center justify-between text-sm">
                      <Link
                        to={`/projects/${p.id}`}
                        className="font-medium hover:text-primary hover:underline"
                      >
                        [{p.key}] {p.name}
                      </Link>
                      <span className="text-xs text-muted-foreground">
                        {p.completed_tasks}/{p.total_tasks} tasks · {p.progress}%
                      </span>
                    </div>
                    <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
                      <div
                        className="h-full bg-primary transition-all"
                        style={{ width: `${p.progress}%` }}
                      />
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
