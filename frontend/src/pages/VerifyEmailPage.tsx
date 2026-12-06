import { useEffect, useRef } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { AuthLayout } from "@/components/layout/AuthLayout";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useVerifyEmail } from "@/features/auth/api";
import { extractApiError } from "@/lib/api";

export function VerifyEmailPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const verifyEmail = useVerifyEmail();
  const submitted = useRef(false);

  useEffect(() => {
    if (token && !submitted.current) {
      submitted.current = true;
      verifyEmail.mutate(token);
    }
  }, [token, verifyEmail]);

  return (
    <AuthLayout>
      <Card>
        <CardHeader>
          <CardTitle>Email verification</CardTitle>
          <CardDescription>Confirming your TaskFlow email address.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {!token && (
            <Alert variant="destructive">
              Verification token is missing. Check the link in your email.
            </Alert>
          )}
          {verifyEmail.isPending && <Alert>Verifying your email address...</Alert>}
          {verifyEmail.isSuccess && (
            <Alert variant="success">{verifyEmail.data.detail}</Alert>
          )}
          {verifyEmail.isError && (
            <Alert variant="destructive">{extractApiError(verifyEmail.error)}</Alert>
          )}
          <Link to="/dashboard">
            <Button className="w-full">Continue to TaskFlow</Button>
          </Link>
        </CardContent>
      </Card>
    </AuthLayout>
  );
}
