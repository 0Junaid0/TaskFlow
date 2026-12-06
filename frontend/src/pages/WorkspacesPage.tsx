import { zodResolver } from "@hookform/resolvers/zod";
import { Building2, Check, Plus, Search, Settings, X } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  useAcceptInvitation,
  useCreateWorkspace,
  useMyPendingInvitations,
  useRejectInvitation,
  useWorkspaces,
} from "@/features/workspaces/api";
import { createWorkspaceSchema, type CreateWorkspaceValues } from "@/features/workspaces/schemas";
import { extractApiError } from "@/lib/api";
import { useWorkspaceStore } from "@/stores/workspaceStore";
import { WORKSPACE_ROLE_LABELS } from "@/types/workspace";

export function WorkspacesPage() {
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [showArchived, setShowArchived] = useState(false);
  const [showCreate, setShowCreate] = useState(false);

  const activeWorkspaceId = useWorkspaceStore((s) => s.activeWorkspaceId);
  const setActiveWorkspaceId = useWorkspaceStore((s) => s.setActiveWorkspaceId);

  const workspacesQuery = useWorkspaces({ is_archived: showArchived, search: search || undefined });
  const invitationsQuery = useMyPendingInvitations();
  const createWorkspace = useCreateWorkspace();
  const acceptInvitation = useAcceptInvitation();
  const rejectInvitation = useRejectInvitation();

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<CreateWorkspaceValues>({
    resolver: zodResolver(createWorkspaceSchema),
  });

  const onCreateSubmit = async (values: CreateWorkspaceValues) => {
    try {
      const created = await createWorkspace.mutateAsync(values);
      setActiveWorkspaceId(created.id);
      reset();
      setShowCreate(false);
    } catch {
      // surfaced via mutation error state
    }
  };

  const pendingInvites = invitationsQuery.data?.results ?? [];
  const workspaces = workspacesQuery.data?.results ?? [];

  return (
    <div className="max-w-5xl space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Workspaces</h1>
          <p className="text-muted-foreground">
            Switch between isolated team workspaces or create a new one.
          </p>
        </div>
        <Button onClick={() => setShowCreate((v) => !v)}>
          <Plus className="h-4 w-4 mr-2" />
          New workspace
        </Button>
      </div>

      {showCreate && (
        <Card>
          <CardHeader>
            <CardTitle>Create workspace</CardTitle>
            <CardDescription>
              You will be assigned as the Owner with full administrative access.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit(onCreateSubmit)} className="space-y-4" noValidate>
              {createWorkspace.isError && (
                <Alert variant="destructive">{extractApiError(createWorkspace.error)}</Alert>
              )}
              <div className="space-y-2">
                <Label htmlFor="ws-name">Workspace name</Label>
                <Input id="ws-name" placeholder="Acme Engineering" {...register("name")} />
                {errors.name && <p className="text-xs text-red-600">{errors.name.message}</p>}
              </div>
              <div className="space-y-2">
                <Label htmlFor="ws-description">Description</Label>
                <Input
                  id="ws-description"
                  placeholder="Optional team description"
                  {...register("description")}
                />
              </div>
              <div className="flex gap-2">
                <Button type="submit" disabled={createWorkspace.isPending}>
                  {createWorkspace.isPending ? "Creating..." : "Create workspace"}
                </Button>
                <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>
                  Cancel
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {pendingInvites.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Pending invitations</CardTitle>
            <CardDescription>You have been invited to join these workspaces.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {pendingInvites.map((inv) => (
              <div
                key={inv.id}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-md border border-border p-3"
              >
                <div>
                  <p className="font-medium">{inv.workspace_name}</p>
                  <p className="text-xs text-muted-foreground">
                    Role: {WORKSPACE_ROLE_LABELS[inv.role]}
                    {inv.invited_by_email ? ` · Invited by ${inv.invited_by_email}` : ""}
                  </p>
                </div>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    onClick={async () => {
                      const membership = await acceptInvitation.mutateAsync({
                        invitation_id: inv.id,
                      });
                      setActiveWorkspaceId(membership.workspace_id);
                    }}
                    disabled={acceptInvitation.isPending}
                  >
                    <Check className="h-3.5 w-3.5 mr-1" />
                    Accept
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => rejectInvitation.mutate({ invitation_id: inv.id })}
                    disabled={rejectInvitation.isPending}
                  >
                    <X className="h-3.5 w-3.5 mr-1" />
                    Decline
                  </Button>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <div className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
        <div className="relative flex-1 max-w-sm">
          <Search className="h-4 w-4 text-muted-foreground absolute left-3 top-3" />
          <Input
            aria-label="Search workspaces"
            placeholder="Search workspaces..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>
        <div className="flex gap-2">
          <Button
            size="sm"
            variant={!showArchived ? "default" : "outline"}
            onClick={() => setShowArchived(false)}
          >
            Active
          </Button>
          <Button
            size="sm"
            variant={showArchived ? "default" : "outline"}
            onClick={() => setShowArchived(true)}
          >
            Archived
          </Button>
        </div>
      </div>

      {workspacesQuery.isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2">
          {[1, 2].map((n) => (
            <div key={n} className="h-36 rounded-lg border border-border bg-muted/40 animate-pulse" />
          ))}
        </div>
      ) : workspacesQuery.isError ? (
        <Alert variant="destructive">{extractApiError(workspacesQuery.error)}</Alert>
      ) : workspaces.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center space-y-3">
            <Building2 className="h-8 w-8 text-muted-foreground mx-auto" />
            <p className="font-medium">
              {showArchived ? "No archived workspaces" : "No workspaces yet"}
            </p>
            <p className="text-sm text-muted-foreground">
              {showArchived
                ? "Archived workspaces will appear here."
                : "Create your first workspace to start organizing projects and tasks."}
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {workspaces.map((ws) => {
            const isActive = ws.id === activeWorkspaceId;
            return (
              <Card key={ws.id} className={isActive ? "border-primary" : undefined}>
                <CardHeader>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <CardTitle className="text-lg">{ws.name}</CardTitle>
                      <CardDescription>
                        {ws.current_user_role
                          ? WORKSPACE_ROLE_LABELS[ws.current_user_role]
                          : "Member"}{" "}
                        · {ws.member_count} {ws.member_count === 1 ? "member" : "members"}
                      </CardDescription>
                    </div>
                    {isActive && (
                      <span className="rounded-full bg-primary/10 text-primary px-2.5 py-0.5 text-xs font-medium">
                        Active
                      </span>
                    )}
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  {ws.description && (
                    <p className="text-sm text-muted-foreground line-clamp-2">{ws.description}</p>
                  )}
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant={isActive ? "outline" : "default"}
                      onClick={() => {
                        setActiveWorkspaceId(ws.id);
                        navigate("/dashboard");
                      }}
                    >
                      {isActive ? "Open" : "Switch to workspace"}
                    </Button>
                    <Link to={`/workspaces/${ws.id}/settings`}>
                      <Button size="sm" variant="ghost">
                        <Settings className="h-4 w-4 mr-1" />
                        Settings
                      </Button>
                    </Link>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
