import { Link } from "react-router-dom";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useResendVerification } from "@/features/auth/api";
import { extractApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";

export function DashboardPage() {
  const user = useAuthStore((s) => s.user);
  const resendVerification = useResendVerification();

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          Welcome{user?.first_name ? `, ${user.first_name}` : ""}
        </h1>
        <p className="text-muted-foreground">
          Your TaskFlow account is active. Multi-tenant workspaces and projects will appear here in
          Phase 3 &amp; 4.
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

      <div className="grid gap-4 sm:grid-cols-2">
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

        <Card>
          <CardHeader>
            <CardTitle>Workspaces</CardTitle>
            <CardDescription>
              Create isolated team workspaces, invite members, and manage roles.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-muted-foreground">Coming next in Phase 3.</p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
