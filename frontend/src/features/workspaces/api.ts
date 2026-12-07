import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type {
  PaginatedResponse,
  Workspace,
  WorkspaceActivityItem,
  WorkspaceInvitation,
  WorkspaceMember,
  WorkspaceRole,
} from "@/types/workspace";

export const workspaceKeys = {
  all: ["workspaces"] as const,
  list: (params?: { is_archived?: boolean; search?: string }) =>
    ["workspaces", "list", params ?? {}] as const,
  detail: (id: string) => ["workspaces", "detail", id] as const,
  members: (id: string) => ["workspaces", "members", id] as const,
  invitations: (id: string) => ["workspaces", "invitations", id] as const,
  myInvitations: ["workspaces", "invitations", "mine"] as const,
  activity: (id: string) => ["workspaces", "activity", id] as const,
};

export function useWorkspaces(params?: { is_archived?: boolean; search?: string }) {
  return useQuery({
    queryKey: workspaceKeys.list(params),
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<Workspace>>("/workspaces/", { params });
      return data;
    },
  });
}

export function useWorkspace(workspaceId: string | null | undefined) {
  return useQuery({
    queryKey: workspaceKeys.detail(workspaceId ?? ""),
    enabled: Boolean(workspaceId),
    queryFn: async () => {
      const { data } = await api.get<Workspace>(`/workspaces/${workspaceId}/`);
      return data;
    },
  });
}

export function useCreateWorkspace() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: { name: string; description?: string }) => {
      const { data } = await api.post<Workspace>("/workspaces/", payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: workspaceKeys.all });
    },
  });
}

export function useUpdateWorkspace(workspaceId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: {
      name?: string;
      description?: string;
      settings?: Workspace["settings"];
    }) => {
      const { data } = await api.patch<Workspace>(`/workspaces/${workspaceId}/`, payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: workspaceKeys.all });
    },
  });
}

export function useArchiveWorkspace(workspaceId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (archive: boolean) => {
      const action = archive ? "archive" : "unarchive";
      const { data } = await api.post<Workspace>(`/workspaces/${workspaceId}/${action}/`);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: workspaceKeys.all });
    },
  });
}

export function useTransferOwnership(workspaceId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: { member_id: string; confirm_name: string }) => {
      const { data } = await api.post<WorkspaceMember>(
        `/workspaces/${workspaceId}/transfer-ownership/`,
        payload
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: workspaceKeys.all });
    },
  });
}

export function useDeleteWorkspace(workspaceId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (confirmName: string) => {
      await api.delete(`/workspaces/${workspaceId}/`, {
        data: { confirm_name: confirmName },
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: workspaceKeys.all });
    },
  });
}

export function useWorkspaceMembers(workspaceId: string | null | undefined) {
  return useQuery({
    queryKey: workspaceKeys.members(workspaceId ?? ""),
    enabled: Boolean(workspaceId),
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<WorkspaceMember>>(
        `/workspaces/${workspaceId}/members/`
      );
      return data;
    },
  });
}

export function useUpdateMemberRole(workspaceId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ memberId, role }: { memberId: string; role: WorkspaceRole }) => {
      const { data } = await api.patch<WorkspaceMember>(
        `/workspaces/${workspaceId}/members/${memberId}/`,
        { role }
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: workspaceKeys.members(workspaceId) });
      queryClient.invalidateQueries({ queryKey: workspaceKeys.activity(workspaceId) });
    },
  });
}

export function useRemoveMember(workspaceId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (memberId: string) => {
      await api.delete(`/workspaces/${workspaceId}/members/${memberId}/`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: workspaceKeys.all });
    },
  });
}

export function useWorkspaceInvitations(workspaceId: string | undefined, enabled = true) {
  return useQuery({
    queryKey: workspaceKeys.invitations(workspaceId ?? ""),
    enabled: Boolean(workspaceId) && enabled,
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<WorkspaceInvitation>>(
        `/workspaces/${workspaceId}/invitations/`
      );
      return data;
    },
  });
}

export function useInviteMember(workspaceId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: { email: string; role: WorkspaceRole }) => {
      const { data } = await api.post<WorkspaceInvitation>(
        `/workspaces/${workspaceId}/invitations/`,
        payload
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: workspaceKeys.invitations(workspaceId) });
      queryClient.invalidateQueries({ queryKey: workspaceKeys.activity(workspaceId) });
    },
  });
}

export function useRevokeInvitation(workspaceId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (invitationId: string) => {
      await api.delete(`/workspaces/${workspaceId}/invitations/${invitationId}/`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: workspaceKeys.invitations(workspaceId) });
      queryClient.invalidateQueries({ queryKey: workspaceKeys.activity(workspaceId) });
    },
  });
}

export function useMyPendingInvitations() {
  return useQuery({
    queryKey: workspaceKeys.myInvitations,
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<WorkspaceInvitation>>(
        "/workspaces/invitations/mine/"
      );
      return data;
    },
  });
}

export function useAcceptInvitation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: { token?: string; invitation_id?: string }) => {
      const { data } = await api.post<WorkspaceMember>("/workspaces/invitations/accept/", payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: workspaceKeys.all });
    },
  });
}

export function useRejectInvitation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: { token?: string; invitation_id?: string }) => {
      const { data } = await api.post<WorkspaceInvitation>(
        "/workspaces/invitations/reject/",
        payload
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: workspaceKeys.myInvitations });
    },
  });
}

export function useWorkspaceActivity(workspaceId: string | undefined) {
  return useQuery({
    queryKey: workspaceKeys.activity(workspaceId ?? ""),
    enabled: Boolean(workspaceId),
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<WorkspaceActivityItem>>(
        `/workspaces/${workspaceId}/activity/`
      );
      return data;
    },
  });
}
