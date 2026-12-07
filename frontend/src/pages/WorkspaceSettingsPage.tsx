import { zodResolver } from "@hookform/resolvers/zod";
import { Archive, Trash2, UserPlus } from "lucide-react";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate, useParams } from "react-router-dom";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  useArchiveWorkspace,
  useDeleteWorkspace,
  useInviteMember,
  useRemoveMember,
  useRevokeInvitation,
  useTransferOwnership,
  useUpdateMemberRole,
  useUpdateWorkspace,
  useWorkspace,
  useWorkspaceActivity,
  useWorkspaceInvitations,
  useWorkspaceMembers,
} from "@/features/workspaces/api";
import {
  inviteMemberSchema,
  updateWorkspaceSchema,
  type InviteMemberValues,
  type UpdateWorkspaceValues,
} from "@/features/workspaces/schemas";
import { extractApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import { useWorkspaceStore } from "@/stores/workspaceStore";
import { WORKSPACE_ROLE_LABELS, type WorkspaceRole } from "@/types/workspace";

const ASSIGNABLE_ROLES: WorkspaceRole[] = [
  "owner",
  "admin",
  "project_manager",
  "member",
  "guest",
];

export function WorkspaceSettingsPage() {
  const { workspaceId = "" } = useParams();
  const navigate = useNavigate();
  const currentUser = useAuthStore((s) => s.user);
  const activeWorkspaceId = useWorkspaceStore((s) => s.activeWorkspaceId);
  const setActiveWorkspaceId = useWorkspaceStore((s) => s.setActiveWorkspaceId);
  const [confirmDeleteName, setConfirmDeleteName] = useState("");
  const [transferMemberId, setTransferMemberId] = useState("");
  const [confirmTransferName, setConfirmTransferName] = useState("");

  const workspaceQuery = useWorkspace(workspaceId);
  const workspace = workspaceQuery.data;
  const isOwner = workspace?.current_user_role === "owner";
  const isAdmin = isOwner || workspace?.current_user_role === "admin";

  const membersQuery = useWorkspaceMembers(workspaceId);
  const invitationsQuery = useWorkspaceInvitations(workspaceId, isAdmin);
  const activityQuery = useWorkspaceActivity(workspaceId);

  const updateWorkspace = useUpdateWorkspace(workspaceId);
  const archiveWorkspace = useArchiveWorkspace(workspaceId);
  const deleteWorkspace = useDeleteWorkspace(workspaceId);
  const transferOwnership = useTransferOwnership(workspaceId);
  const inviteMember = useInviteMember(workspaceId);
  const revokeInvitation = useRevokeInvitation(workspaceId);
  const updateMemberRole = useUpdateMemberRole(workspaceId);
  const removeMember = useRemoveMember(workspaceId);

  const settingsForm = useForm<UpdateWorkspaceValues>({
    resolver: zodResolver(updateWorkspaceSchema),
    defaultValues: {
      name: "",
      description: "",
      timezone: "UTC",
      allow_guest_comments: true,
    },
  });

  useEffect(() => {
    if (workspace) {
      settingsForm.reset({
        name: workspace.name,
        description: workspace.description,
        timezone: workspace.settings?.timezone ?? "UTC",
        allow_guest_comments: workspace.settings?.allow_guest_comments ?? true,
      });
    }
  }, [workspace, settingsForm]);

  const inviteForm = useForm<InviteMemberValues>({
    resolver: zodResolver(inviteMemberSchema),
    defaultValues: { email: "", role: "member" },
  });

  if (workspaceQuery.isLoading) {
    return <div className="h-48 rounded-lg bg-muted/40 animate-pulse" />;
  }

  if (workspaceQuery.isError || !workspace) {
    return (
      <Alert variant="destructive">
        {extractApiError(workspaceQuery.error)}
      </Alert>
    );
  }

  const handleSettingsSubmit = async (values: UpdateWorkspaceValues) => {
    try {
      await updateWorkspace.mutateAsync({
        name: values.name,
        description: values.description,
        settings: {
          timezone: values.timezone,
          allow_guest_comments: values.allow_guest_comments,
        },
      });
    } catch {
      // surfaced via mutation error state
    }
  };

  const handleInviteSubmit = async (values: InviteMemberValues) => {
    try {
      await inviteMember.mutateAsync(values);
      inviteForm.reset({ email: "", role: "member" });
    } catch {
      // surfaced via mutation error state
    }
  };

  const handleDelete = async () => {
    try {
      await deleteWorkspace.mutateAsync(confirmDeleteName);
      if (activeWorkspaceId === workspace.id) {
        setActiveWorkspaceId(null);
      }
      navigate("/workspaces", { replace: true });
    } catch {
      // surfaced via mutation error state
    }
  };

  const members = membersQuery.data?.results ?? [];
  const invitations = invitationsQuery.data?.results ?? [];
  const activity = activityQuery.data?.results ?? [];

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{workspace.name} — Settings</h1>
        <p className="text-muted-foreground">
          Manage workspace configuration, members, invitations, and audit history.
        </p>
      </div>

      {workspace.is_archived && (
        <Alert>
          This workspace is archived and read-only. Restore it below to make changes.
        </Alert>
      )}

      <Card>
        <CardHeader>
          <CardTitle>General settings</CardTitle>
          <CardDescription>Workspace identity and defaults.</CardDescription>
        </CardHeader>
        <CardContent>
          <form
            onSubmit={settingsForm.handleSubmit(handleSettingsSubmit)}
            className="space-y-4"
            noValidate
          >
            {updateWorkspace.isError && (
              <Alert variant="destructive">{extractApiError(updateWorkspace.error)}</Alert>
            )}
            {updateWorkspace.isSuccess && (
              <Alert variant="success">Workspace settings updated.</Alert>
            )}

            <div className="space-y-2">
              <Label htmlFor="settings-name">Workspace name</Label>
              <Input
                id="settings-name"
                disabled={!isAdmin || workspace.is_archived}
                {...settingsForm.register("name")}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="settings-description">Description</Label>
              <Input
                id="settings-description"
                disabled={!isAdmin || workspace.is_archived}
                {...settingsForm.register("description")}
              />
            </div>

            <div className="grid sm:grid-cols-2 gap-4 items-center">
              <div className="space-y-2">
                <Label htmlFor="settings-timezone">Default timezone</Label>
                <Input
                  id="settings-timezone"
                  disabled={!isAdmin || workspace.is_archived}
                  {...settingsForm.register("timezone")}
                />
              </div>
              <label className="flex items-center gap-2 text-sm pt-5">
                <input
                  type="checkbox"
                  disabled={!isAdmin || workspace.is_archived}
                  {...settingsForm.register("allow_guest_comments")}
                />
                Allow guests to comment on tasks
              </label>
            </div>

            {isAdmin && !workspace.is_archived && (
              <Button type="submit" disabled={updateWorkspace.isPending}>
                {updateWorkspace.isPending ? "Saving..." : "Save settings"}
              </Button>
            )}
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Members ({members.length})</CardTitle>
          <CardDescription>Manage workspace access and roles.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {updateMemberRole.isError && (
            <Alert variant="destructive">{extractApiError(updateMemberRole.error)}</Alert>
          )}
          {removeMember.isError && (
            <Alert variant="destructive">{extractApiError(removeMember.error)}</Alert>
          )}

          {members.map((member) => {
            const isSelf = member.user.id === currentUser?.id;
            const canEditRole =
              isAdmin && !workspace.is_archived && (isOwner || member.role !== "owner");
            const canRemove =
              !workspace.is_archived &&
              (isSelf || (isAdmin && (isOwner || member.role !== "owner")));

            return (
              <div
                key={member.id}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-md border border-border p-3"
              >
                <div>
                  <p className="font-medium text-sm">
                    {member.user.full_name || member.user.email}
                    {isSelf ? " (You)" : ""}
                  </p>
                  <p className="text-xs text-muted-foreground">{member.user.email}</p>
                </div>
                <div className="flex items-center gap-2">
                  <select
                    aria-label={`Role for ${member.user.email}`}
                    value={member.role}
                    disabled={!canEditRole || updateMemberRole.isPending}
                    onChange={(e) =>
                      updateMemberRole.mutate({
                        memberId: member.id,
                        role: e.target.value as WorkspaceRole,
                      })
                    }
                    className="h-9 rounded-md border border-border bg-background px-2 text-sm"
                  >
                    {ASSIGNABLE_ROLES.filter((r) => isOwner || r !== "owner").map((role) => (
                      <option key={role} value={role}>
                        {WORKSPACE_ROLE_LABELS[role]}
                      </option>
                    ))}
                  </select>
                  {canRemove && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => removeMember.mutate(member.id)}
                      disabled={removeMember.isPending}
                    >
                      {isSelf ? "Leave" : "Remove"}
                    </Button>
                  )}
                </div>
              </div>
            );
          })}
        </CardContent>
      </Card>

      {isAdmin && (
        <Card>
          <CardHeader>
            <CardTitle>Invitations</CardTitle>
            <CardDescription>Invite teammates by email and manage pending invites.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {!workspace.is_archived && (
              <form
                onSubmit={inviteForm.handleSubmit(handleInviteSubmit)}
                className="flex flex-col sm:flex-row gap-3"
                noValidate
              >
                <div className="flex-1">
                  <Input
                    aria-label="Invitee email"
                    type="email"
                    placeholder="teammate@company.com"
                    {...inviteForm.register("email")}
                  />
                  {inviteForm.formState.errors.email && (
                    <p className="text-xs text-red-600 mt-1">
                      {inviteForm.formState.errors.email.message}
                    </p>
                  )}
                </div>
                <select
                  aria-label="Invitation role"
                  {...inviteForm.register("role")}
                  className="h-10 rounded-md border border-border bg-background px-3 text-sm"
                >
                  {ASSIGNABLE_ROLES.filter((r) => isOwner || r !== "owner").map((role) => (
                    <option key={role} value={role}>
                      {WORKSPACE_ROLE_LABELS[role]}
                    </option>
                  ))}
                </select>
                <Button type="submit" disabled={inviteMember.isPending}>
                  <UserPlus className="h-4 w-4 mr-2" />
                  {inviteMember.isPending ? "Inviting..." : "Send invite"}
                </Button>
              </form>
            )}

            {inviteMember.isError && (
              <Alert variant="destructive">{extractApiError(inviteMember.error)}</Alert>
            )}
            {inviteMember.isSuccess && <Alert variant="success">Invitation sent.</Alert>}

            <div className="space-y-2">
              {invitations.length === 0 ? (
                <p className="text-sm text-muted-foreground">No invitations yet.</p>
              ) : (
                invitations.map((inv) => (
                  <div
                    key={inv.id}
                    className="flex items-center justify-between rounded-md border border-border p-3 text-sm"
                  >
                    <div>
                      <p className="font-medium">{inv.email}</p>
                      <p className="text-xs text-muted-foreground">
                        {WORKSPACE_ROLE_LABELS[inv.role]} · Status: {inv.status}
                      </p>
                    </div>
                    {inv.status === "pending" && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => revokeInvitation.mutate(inv.id)}
                        disabled={revokeInvitation.isPending}
                      >
                        Revoke
                      </Button>
                    )}
                  </div>
                ))
              )}
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Activity history</CardTitle>
          <CardDescription>Recent workspace security and membership events.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-2">
          {activity.length === 0 ? (
            <p className="text-sm text-muted-foreground">No recorded activity yet.</p>
          ) : (
            activity.map((item) => (
              <div
                key={item.id}
                className="flex flex-col sm:flex-row sm:items-center justify-between text-sm border-b border-border last:border-0 py-2"
              >
                <div>
                  <span className="font-medium">{item.action}</span>
                  {item.actor_name && (
                    <span className="text-muted-foreground"> by {item.actor_name}</span>
                  )}
                </div>
                <span className="text-xs text-muted-foreground">
                  {new Date(item.created_at).toLocaleString()}
                </span>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {isAdmin && (
        <Card className="border-red-500/40">
          <CardHeader>
            <CardTitle className="text-red-600 dark:text-red-400">Danger zone</CardTitle>
            <CardDescription>
              Archive or permanently delete this workspace.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <p className="font-medium text-sm">
                  {workspace.is_archived ? "Restore workspace" : "Archive workspace"}
                </p>
                <p className="text-xs text-muted-foreground">
                  {workspace.is_archived
                    ? "Make this workspace active and editable again."
                    : "Archived workspaces become read-only until restored."}
                </p>
              </div>
              <Button
                variant="outline"
                onClick={() => archiveWorkspace.mutate(!workspace.is_archived)}
                disabled={archiveWorkspace.isPending}
              >
                <Archive className="h-4 w-4 mr-2" />
                {workspace.is_archived ? "Unarchive" : "Archive"}
              </Button>
            </div>

            {isOwner && (
              <div className="border-t border-border pt-4 space-y-3">
                <div>
                  <p className="font-medium text-sm">Transfer workspace ownership</p>
                  <p className="text-xs text-muted-foreground">
                    Select a member and type <strong>{workspace.name}</strong> to transfer
                    ownership (your role becomes Admin).
                  </p>
                </div>
                {transferOwnership.isError && (
                  <Alert variant="destructive">{extractApiError(transferOwnership.error)}</Alert>
                )}
                {transferOwnership.isSuccess && (
                  <Alert variant="success">Ownership transferred.</Alert>
                )}
                <div className="flex flex-col sm:flex-row gap-2">
                  <select
                    aria-label="New owner member"
                    value={transferMemberId}
                    onChange={(e) => setTransferMemberId(e.target.value)}
                    className="h-10 rounded-md border border-border bg-background px-3 text-sm"
                  >
                    <option value="">Select member...</option>
                    {members
                      .filter((m) => m.user.id !== currentUser?.id)
                      .map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.user.full_name || m.user.email}
                        </option>
                      ))}
                  </select>
                  <Input
                    aria-label="Confirm workspace name for transfer"
                    placeholder={workspace.name}
                    value={confirmTransferName}
                    onChange={(e) => setConfirmTransferName(e.target.value)}
                  />
                  <Button
                    variant="outline"
                    disabled={
                      !transferMemberId ||
                      confirmTransferName !== workspace.name ||
                      transferOwnership.isPending
                    }
                    onClick={async () => {
                      await transferOwnership.mutateAsync({
                        member_id: transferMemberId,
                        confirm_name: confirmTransferName,
                      });
                      setTransferMemberId("");
                      setConfirmTransferName("");
                    }}
                  >
                    Transfer ownership
                  </Button>
                </div>
              </div>
            )}

            {isOwner && (
              <div className="border-t border-border pt-4 space-y-3">
                <div>
                  <p className="font-medium text-sm">Delete workspace permanently</p>
                  <p className="text-xs text-muted-foreground">
                    Type <strong>{workspace.name}</strong> below to confirm deletion.
                  </p>
                </div>
                {deleteWorkspace.isError && (
                  <Alert variant="destructive">{extractApiError(deleteWorkspace.error)}</Alert>
                )}
                <div className="flex flex-col sm:flex-row gap-2">
                  <Input
                    aria-label="Confirm workspace name"
                    placeholder={workspace.name}
                    value={confirmDeleteName}
                    onChange={(e) => setConfirmDeleteName(e.target.value)}
                  />
                  <Button
                    variant="destructive"
                    disabled={confirmDeleteName !== workspace.name || deleteWorkspace.isPending}
                    onClick={handleDelete}
                  >
                    <Trash2 className="h-4 w-4 mr-2" />
                    Delete workspace
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
