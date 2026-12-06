import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { AuthLayout } from "@/components/layout/AuthLayout";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAcceptInvitation, useRejectInvitation } from "@/features/workspaces/api";
import { extractApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import { useWorkspaceStore } from "@/stores/workspaceStore";

export function AcceptInvitationPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const navigate = useNavigate();
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const setActiveWorkspaceId = useWorkspaceStore((s) => s.setActiveWorkspaceId);

  const acceptInvitation = useAcceptInvitation();
  const rejectInvitation = useRejectInvitation();

  return (
    <AuthLayout>
      <Card>
        <CardHeader>
          <CardTitle>Workspace invitation</CardTitle>
          <CardDescription>
            Accept or decline your invitation to join a TaskFlow workspace.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {!token ? (
            <Alert variant="destructive">Invitation token is missing.</Alert>
          ) : !isAuthenticated ? (
            <div className="space-y-3">
              <Alert>Sign in with the invited email address to respond to this invitation.</Alert>
              <Link to="/login">
                <Button className="w-full">Sign in</Button>
              </Link>
            </div>
          ) : (
            <>
              {acceptInvitation.isError && (
                <Alert variant="destructive">{extractApiError(acceptInvitation.error)}</Alert>
              )}
              {rejectInvitation.isError && (
                <Alert variant="destructive">{extractApiError(rejectInvitation.error)}</Alert>
              )}
              {rejectInvitation.isSuccess ? (
                <div className="space-y-3">
                  <Alert>Invitation declined.</Alert>
                  <Link to="/workspaces">
                    <Button variant="outline" className="w-full">
                      Go to Workspaces
                    </Button>
                  </Link>
                </div>
              ) : (
                <div className="flex gap-2">
                  <Button
                    className="flex-1"
                    disabled={acceptInvitation.isPending}
                    onClick={async () => {
                      const membership = await acceptInvitation.mutateAsync({ token });
                      setActiveWorkspaceId(membership.workspace_id);
                      navigate("/dashboard", { replace: true });
                    }}
                  >
                    {acceptInvitation.isPending ? "Joining..." : "Accept invitation"}
                  </Button>
                  <Button
                    variant="outline"
                    disabled={rejectInvitation.isPending}
                    onClick={() => rejectInvitation.mutate({ token })}
                  >
                    Decline
                  </Button>
                </div>
              )}
            </>
          )}
        </CardContent>
      </Card>
    </AuthLayout>
  );
}
