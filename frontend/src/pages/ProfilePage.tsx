import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect, type ChangeEvent } from "react";
import { useForm } from "react-hook-form";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  useChangePassword,
  useResendVerification,
  useUpdateProfile,
  useUploadAvatar,
} from "@/features/auth/api";
import {
  changePasswordSchema,
  profileSchema,
  type ChangePasswordFormValues,
  type ProfileFormValues,
} from "@/features/auth/schemas";
import { extractApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";

export function ProfilePage() {
  const user = useAuthStore((s) => s.user);
  const updateProfile = useUpdateProfile();
  const uploadAvatar = useUploadAvatar();
  const changePassword = useChangePassword();
  const resendVerification = useResendVerification();

  const profileForm = useForm<ProfileFormValues>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      first_name: user?.first_name ?? "",
      last_name: user?.last_name ?? "",
      job_title: user?.profile?.job_title ?? "",
      bio: user?.profile?.bio ?? "",
      timezone: user?.profile?.timezone ?? "UTC",
    },
  });

  useEffect(() => {
    if (user) {
      profileForm.reset({
        first_name: user.first_name,
        last_name: user.last_name,
        job_title: user.profile?.job_title ?? "",
        bio: user.profile?.bio ?? "",
        timezone: user.profile?.timezone ?? "UTC",
      });
    }
  }, [user, profileForm]);

  const passwordForm = useForm<ChangePasswordFormValues>({
    resolver: zodResolver(changePasswordSchema),
  });

  const handleProfileSubmit = async (values: ProfileFormValues) => {
    try {
      await updateProfile.mutateAsync(values);
    } catch {
      // handled by mutation error state
    }
  };

  const handlePasswordSubmit = async (values: ChangePasswordFormValues) => {
    try {
      await changePassword.mutateAsync({
        current_password: values.current_password,
        new_password: values.new_password,
      });
      passwordForm.reset();
    } catch {
      // handled by mutation error state
    }
  };

  const handleAvatarChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      uploadAvatar.mutate(file);
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Account &amp; Profile</h1>
        <p className="text-muted-foreground">Manage your profile information and password.</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Profile picture</CardTitle>
          <CardDescription>JPEG, PNG, or WebP up to 2 MB.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {uploadAvatar.isError && (
            <Alert variant="destructive">{extractApiError(uploadAvatar.error)}</Alert>
          )}
          {uploadAvatar.isSuccess && <Alert variant="success">Avatar updated.</Alert>}

          <div className="flex items-center gap-4">
            {user?.profile?.avatar_url ? (
              <img
                src={user.profile.avatar_url}
                alt="User avatar"
                className="h-16 w-16 rounded-full object-cover border border-border"
              />
            ) : (
              <div className="h-16 w-16 rounded-full bg-primary/10 text-primary flex items-center justify-center text-lg font-semibold">
                {(user?.first_name?.[0] || user?.email?.[0] || "U").toUpperCase()}
              </div>
            )}
            <div>
              <Label htmlFor="avatar-upload" className="block mb-2">
                Upload new image
              </Label>
              <Input
                id="avatar-upload"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={handleAvatarChange}
                disabled={uploadAvatar.isPending}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Personal details</CardTitle>
          <CardDescription>
            Email: {user?.email}{" "}
            {user?.is_email_verified ? "(Verified)" : "(Unverified)"}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {user && !user.is_email_verified && (
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => resendVerification.mutate()}
              disabled={resendVerification.isPending}
            >
              Resend verification email
            </Button>
          )}
          {updateProfile.isError && (
            <Alert variant="destructive">{extractApiError(updateProfile.error)}</Alert>
          )}
          {updateProfile.isSuccess && <Alert variant="success">Profile saved.</Alert>}

          <form
            onSubmit={profileForm.handleSubmit(handleProfileSubmit)}
            className="space-y-4"
            noValidate
          >
            <div className="grid sm:grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="first_name">First name</Label>
                <Input id="first_name" {...profileForm.register("first_name")} />
              </div>
              <div className="space-y-2">
                <Label htmlFor="last_name">Last name</Label>
                <Input id="last_name" {...profileForm.register("last_name")} />
              </div>
            </div>

            <div className="grid sm:grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="job_title">Job title</Label>
                <Input id="job_title" {...profileForm.register("job_title")} />
              </div>
              <div className="space-y-2">
                <Label htmlFor="timezone">Timezone</Label>
                <Input id="timezone" {...profileForm.register("timezone")} />
              </div>
            </div>

            <div className="space-y-2">
              <Label htmlFor="bio">Bio</Label>
              <textarea
                id="bio"
                rows={3}
                className="flex w-full rounded-md border border-border bg-background px-3 py-2 text-sm placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                {...profileForm.register("bio")}
              />
            </div>

            <Button type="submit" disabled={updateProfile.isPending}>
              {updateProfile.isPending ? "Saving..." : "Save changes"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Change password</CardTitle>
          <CardDescription>Use a strong password you don&apos;t reuse elsewhere.</CardDescription>
        </CardHeader>
        <CardContent>
          <form
            onSubmit={passwordForm.handleSubmit(handlePasswordSubmit)}
            className="space-y-4"
            noValidate
          >
            {changePassword.isError && (
              <Alert variant="destructive">{extractApiError(changePassword.error)}</Alert>
            )}
            {changePassword.isSuccess && (
              <Alert variant="success">{changePassword.data.detail}</Alert>
            )}

            <div className="space-y-2">
              <Label htmlFor="current_password">Current password</Label>
              <Input
                id="current_password"
                type="password"
                {...passwordForm.register("current_password")}
              />
              {passwordForm.formState.errors.current_password && (
                <p className="text-xs text-red-600">
                  {passwordForm.formState.errors.current_password.message}
                </p>
              )}
            </div>

            <div className="space-y-2">
              <Label htmlFor="new_password">New password</Label>
              <Input
                id="new_password"
                type="password"
                {...passwordForm.register("new_password")}
              />
              {passwordForm.formState.errors.new_password && (
                <p className="text-xs text-red-600">
                  {passwordForm.formState.errors.new_password.message}
                </p>
              )}
            </div>

            <div className="space-y-2">
              <Label htmlFor="confirm_password">Confirm new password</Label>
              <Input
                id="confirm_password"
                type="password"
                {...passwordForm.register("confirm_password")}
              />
              {passwordForm.formState.errors.confirm_password && (
                <p className="text-xs text-red-600">
                  {passwordForm.formState.errors.confirm_password.message}
                </p>
              )}
            </div>

            <Button type="submit" disabled={changePassword.isPending}>
              {changePassword.isPending ? "Updating..." : "Update password"}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
