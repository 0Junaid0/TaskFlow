import { Link } from "react-router-dom";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useResendVerification } from "@/features/auth/api";
import { usePersonalProjects, useWorkspaceProjects } from "@/features/projects/api";
import { useWorkspace } from "@/features/workspaces/api";
import { extractApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import { useWorkspaceStore } from "@/stores/workspaceStore";
import { WORKSPACE_ROLE_LABELS } from "@/types/workspace";

export function DashboardPage() {
  const user = useAuthStore((s) => s.user);
  const activeWorkspaceId = useWorkspaceStore((s) => s.activeWorkspaceId);
  const activeWorkspaceQuery = useWorkspace(activeWorkspaceId);
  const activeWorkspace = activeWorkspaceQuery.data;
  const projectsQuery = useWorkspaceProjects(activeWorkspaceId);
  const personalProjectsQuery = usePersonalProjects();
  const resendVerification = useResendVerification();

  const role = activeWorkspace?.current_user_role ?? null;
  const isAdminOrOwner = role === "owner" || role === "admin";
  const isGuest = role === "guest";
  const isPlatformAdmin = user?.platform_role === "platform_admin";
  const projectCount = projectsQuery.data?.count ?? 0;
  const personalCount = personalProjectsQuery.data?.count ?? 0;

  return (
    <div className="max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          Welcome{user?.first_name ? `, ${user.first_name}` : ""}
        </h1>
        <p className="text-muted-foreground">
          {activeWorkspace && role
            ? `${activeWorkspace.name} · ${WORKSPACE_ROLE_LABELS[role]} Dashboard`
            : "Individual Workspace · Manage your personal projects or join a team."}
        </p>
      </div>

      {user && !user.is_email_verified && (
        <Alert className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <span>
            Your email address <strong>{user.email}</strong> is not verified yet.
          </span>
          <Button
            size="sm"
            variant="outline"
            onClick={() => resendVerification.mutate()}
            disabled={resendVerification.isPending}
          >
            {resendVerification.isPending ? "Sending..." : "Resend verification email"}
          </Button>
        </Alert>
      )}

      {resendVerification.isSuccess && (
        <Alert variant="success">{resendVerification.data.detail}</Alert>
      )}
      {resendVerification.isError && (
        <Alert variant="destructive">{extractApiError(resendVerification.error)}</Alert>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {isPlatformAdmin && (
          <Card className="border-primary/50">
            <CardHeader>
              <CardTitle>Platform Administration</CardTitle>
              <CardDescription>
                Manage users, workspaces, suspensions, and platform-wide audit logs.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Link to="/platform-admin">
                <Button>Open Platform Console</Button>
              </Link>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader>
            <CardTitle>
              {isGuest ? `Invited Projects (${projectCount})` : `Projects (${projectCount})`}
            </CardTitle>
            <CardDescription>
              {isGuest
                ? "Projects you have been explicitly invited to review."
                : activeWorkspace
                  ? `Active projects inside ${activeWorkspace.name}.`
                  : "Select or create a workspace to collaborate with a team."}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link to="/projects">
              <Button>View projects</Button>
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Personal Projects ({personalCount})</CardTitle>
            <CardDescription>
              Private personal tasks and productivity analytics isolated from team workspaces.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link to="/personal">
              <Button variant="outline">Open Personal Mode</Button>
            </Link>
          </CardContent>
        </Card>

        {!isGuest && activeWorkspace && (
          <Card>
            <CardHeader>
              <CardTitle>Analytics</CardTitle>
              <CardDescription>
                Track completion rates, project progress, and team workload.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Link to="/analytics">
                <Button variant="outline">View analytics</Button>
              </Link>
            </CardContent>
          </Card>
        )}

        {isAdminOrOwner && activeWorkspace && (
          <Card>
            <CardHeader>
              <CardTitle>Workspace Administration</CardTitle>
              <CardDescription>
                Manage members, invitations, roles, and workspace settings.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Link to={`/workspaces/${activeWorkspace.id}/settings`}>
                <Button variant="outline">Workspace settings</Button>
              </Link>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader>
            <CardTitle>Profile &amp; Security</CardTitle>
            <CardDescription>
              Update your personal details, avatar, password, and notification preferences.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link to="/profile">
              <Button variant="outline">Manage profile</Button>
            </Link>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
