import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link, useSearchParams } from "react-router-dom";

import { AuthLayout } from "@/components/layout/AuthLayout";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useConfirmPasswordReset } from "@/features/auth/api";
import { resetPasswordSchema, type ResetPasswordFormValues } from "@/features/auth/schemas";
import { extractApiError } from "@/lib/api";

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const confirmReset = useConfirmPasswordReset();

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ResetPasswordFormValues>({
    resolver: zodResolver(resetPasswordSchema),
  });

  const onSubmit = async (values: ResetPasswordFormValues) => {
    try {
      await confirmReset.mutateAsync({ token, new_password: values.new_password });
    } catch {
      // handled by mutation error state
    }
  };

  return (
    <AuthLayout>
      <Card>
        <CardHeader>
          <CardTitle>Choose a new password</CardTitle>
          <CardDescription>Enter a strong new password for your TaskFlow account.</CardDescription>
        </CardHeader>
        <CardContent>
          {!token ? (
            <Alert variant="destructive">
              Reset token is missing. Please request a new password reset link.
            </Alert>
          ) : confirmReset.isSuccess ? (
            <div className="space-y-4">
              <Alert variant="success">{confirmReset.data.detail}</Alert>
              <Link to="/login">
                <Button className="w-full">Sign in with new password</Button>
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
              {confirmReset.isError && (
                <Alert variant="destructive">{extractApiError(confirmReset.error)}</Alert>
              )}

              <div className="space-y-2">
                <Label htmlFor="new_password">New password</Label>
                <Input id="new_password" type="password" {...register("new_password")} />
                {errors.new_password && (
                  <p className="text-xs text-red-600">{errors.new_password.message}</p>
                )}
              </div>

              <div className="space-y-2">
                <Label htmlFor="confirm_password">Confirm new password</Label>
                <Input id="confirm_password" type="password" {...register("confirm_password")} />
                {errors.confirm_password && (
                  <p className="text-xs text-red-600">{errors.confirm_password.message}</p>
                )}
              </div>

              <Button type="submit" className="w-full" disabled={confirmReset.isPending}>
                {confirmReset.isPending ? "Updating password..." : "Reset password"}
              </Button>
            </form>
          )}
        </CardContent>
      </Card>
    </AuthLayout>
  );
}
