import { ShieldCheck } from "lucide-react";
import { useState } from "react";

import { AccessDenied } from "@/components/AccessDenied";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  usePlatformAnalytics,
  usePlatformAuditLogs,
  usePlatformUsers,
  usePlatformWorkspaces,
  useToggleUserSuspension,
  useToggleWorkspaceSuspension,
} from "@/features/platform/api";
import { extractApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";

export function PlatformAdminPage() {
  const user = useAuthStore((s) => s.user);
  const isPlatformAdmin = user?.platform_role === "platform_admin";
  const [userSearch, setUserSearch] = useState("");
  const [wsSearch, setWsSearch] = useState("");

  const analyticsQuery = usePlatformAnalytics(isPlatformAdmin);
  const usersQuery = usePlatformUsers(userSearch || undefined, isPlatformAdmin);
  const workspacesQuery = usePlatformWorkspaces(wsSearch || undefined, isPlatformAdmin);
  const auditQuery = usePlatformAuditLogs(isPlatformAdmin);

  const toggleUser = useToggleUserSuspension();
  const toggleWs = useToggleWorkspaceSuspension();

  if (!isPlatformAdmin) {
    return (
      <AccessDenied
        title="Platform Administrator access required"
        description="Only authorized Platform Administrators can access system-wide controls and audit logs."
      />
    );
  }

  const stats = analyticsQuery.data;
  const users = usersQuery.data?.results ?? [];
  const workspaces = workspacesQuery.data?.results ?? [];
  const auditLogs = auditQuery.data?.results ?? [];

  return (
    <div className="max-w-6xl space-y-6">
      <div className="flex items-center gap-2">
        <ShieldCheck className="h-6 w-6 text-primary" />
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Platform Administration</h1>
          <p className="text-muted-foreground">
            Monitor platform health, manage accounts &amp; workspaces, and inspect audited events.
          </p>
        </div>
      </div>

      {(toggleUser.isError || toggleWs.isError) && (
        <Alert variant="destructive">
          {extractApiError(toggleUser.error || toggleWs.error)}
        </Alert>
      )}

      {stats && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Users</CardDescription>
              <CardTitle className="text-3xl">{stats.total_users}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              {stats.active_users} active · {stats.suspended_users} suspended
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Workspaces</CardDescription>
              <CardTitle className="text-3xl">{stats.total_workspaces}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              {stats.active_workspaces} active · {stats.suspended_workspaces} suspended
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Projects</CardDescription>
              <CardTitle className="text-3xl">{stats.total_projects}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              {stats.active_projects} active
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Tasks &amp; Audit Events</CardDescription>
              <CardTitle className="text-3xl">{stats.total_tasks}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              {stats.total_audit_events} audit events logged
            </CardContent>
          </Card>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Registered users</CardTitle>
            <CardDescription>Suspend or reactivate accounts (all actions audited).</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <Input
              aria-label="Search platform users"
              placeholder="Search by email or name..."
              value={userSearch}
              onChange={(e) => setUserSearch(e.target.value)}
            />
            <div className="space-y-2 max-h-80 overflow-y-auto">
              {users.map((u) => (
                <div
                  key={u.id}
                  className="flex items-center justify-between gap-2 rounded-md border border-border p-2.5 text-sm"
                >
                  <div className="min-w-0">
                    <p className="font-medium truncate">
                      {u.full_name || u.email}
                      {u.platform_role === "platform_admin" && (
                        <span className="ml-2 text-xs text-primary font-semibold">Admin</span>
                      )}
                    </p>
                    <p className="text-xs text-muted-foreground truncate">
                      {u.email} · {u.is_suspended ? "Suspended" : "Active"}
                    </p>
                  </div>
                  {u.id !== user?.id && (
                    <Button
                      size="sm"
                      variant={u.is_suspended ? "outline" : "destructive"}
                      disabled={toggleUser.isPending}
                      onClick={() =>
                        toggleUser.mutate({
                          userId: u.id,
                          suspend: !u.is_suspended,
                          reason: "Suspended via Platform Console",
                        })
                      }
                    >
                      {u.is_suspended ? "Reactivate" : "Suspend"}
                    </Button>
                  )}
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Workspaces</CardTitle>
            <CardDescription>Metadata overview and workspace suspension controls.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <Input
              aria-label="Search platform workspaces"
              placeholder="Search workspaces..."
              value={wsSearch}
              onChange={(e) => setWsSearch(e.target.value)}
            />
            <div className="space-y-2 max-h-80 overflow-y-auto">
              {workspaces.map((ws) => (
                <div
                  key={ws.id}
                  className="flex items-center justify-between gap-2 rounded-md border border-border p-2.5 text-sm"
                >
                  <div className="min-w-0">
                    <p className="font-medium truncate">{ws.name}</p>
                    <p className="text-xs text-muted-foreground">
                      {ws.member_count} members · {ws.project_count} projects ·{" "}
                      {ws.is_suspended ? "Suspended" : ws.is_archived ? "Archived" : "Active"}
                    </p>
                  </div>
                  <Button
                    size="sm"
                    variant={ws.is_suspended ? "outline" : "destructive"}
                    disabled={toggleWs.isPending}
                    onClick={() =>
                      toggleWs.mutate({
                        workspaceId: ws.id,
                        suspend: !ws.is_suspended,
                        reason: "Suspended via Platform Console",
                      })
                    }
                  >
                    {ws.is_suspended ? "Reactivate" : "Suspend"}
                  </Button>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Platform audit logs</CardTitle>
          <CardDescription>Immutable security and administrative event trail.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-2 max-h-72 overflow-y-auto">
          {auditLogs.map((log) => (
            <div
              key={log.id}
              className="flex flex-col sm:flex-row sm:items-center justify-between text-sm border-b border-border last:border-0 py-2"
            >
              <span>
                <strong className="font-medium">{log.action}</strong>
                {log.actor_name && (
                  <span className="text-muted-foreground"> by {log.actor_name}</span>
                )}
              </span>
              <span className="text-xs text-muted-foreground">
                {new Date(log.created_at).toLocaleString()}
              </span>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
