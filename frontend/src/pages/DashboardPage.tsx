import { Link } from "react-router-dom";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useResendVerification } from "@/features/auth/api";
import { useWorkspaceProjects } from "@/features/projects/api";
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
  const projectCount = projectsQuery.data?.count ?? 0;
  const resendVerification = useResendVerification();

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          Welcome{user?.first_name ? `, ${user.first_name}` : ""}
        </h1>
        <p className="text-muted-foreground">
          {activeWorkspace
            ? `Active workspace: ${activeWorkspace.name}`
            : "Select or create a workspace to start managing projects."}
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

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Projects ({projectCount})</CardTitle>
            <CardDescription>
              {activeWorkspace
                ? `Active projects inside ${activeWorkspace.name}.`
                : "Select a workspace to view its projects."}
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
            <CardTitle>{activeWorkspace ? activeWorkspace.name : "Workspaces"}</CardTitle>
            <CardDescription>
              {activeWorkspace
                ? `${
                    activeWorkspace.current_user_role
                      ? WORKSPACE_ROLE_LABELS[activeWorkspace.current_user_role]
                      : "Member"
                  } · ${activeWorkspace.member_count} ${
                    activeWorkspace.member_count === 1 ? "member" : "members"
                  }`
                : "Create isolated team workspaces, invite members, and manage roles."}
            </CardDescription>
          </CardHeader>
          <CardContent className="flex gap-2">
            <Link to="/workspaces">
              <Button variant="outline">All workspaces</Button>
            </Link>
            {activeWorkspace && (
              <Link to={`/workspaces/${activeWorkspace.id}/settings`}>
                <Button>Workspace settings</Button>
              </Link>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Profile &amp; Security</CardTitle>
            <CardDescription>
              Update your personal details, upload an avatar, or change your password.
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
