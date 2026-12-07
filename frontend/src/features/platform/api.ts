import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { PaginatedResponse, WorkspaceActivityItem } from "@/types/workspace";

export interface PlatformAnalytics {
  total_users: number;
  active_users: number;
  suspended_users: number;
  platform_admins: number;
  total_workspaces: number;
  active_workspaces: number;
  suspended_workspaces: number;
  total_projects: number;
  active_projects: number;
  total_tasks: number;
  total_audit_events: number;
}

export interface PlatformUser {
  id: string;
  email: string;
  full_name: string;
  platform_role: "standard_user" | "platform_admin";
  is_active: boolean;
  is_suspended: boolean;
  suspended_reason: string;
  created_at: string;
}

export interface PlatformWorkspace {
  id: string;
  name: string;
  slug: string;
  is_archived: boolean;
  is_suspended: boolean;
  suspended_reason: string;
  member_count: number;
  project_count: number;
  created_at: string;
}

export function usePlatformAnalytics(enabled = true) {
  return useQuery({
    queryKey: ["platform", "analytics"],
    enabled,
    queryFn: async () => {
      const { data } = await api.get<PlatformAnalytics>("/platform/analytics/");
      return data;
    },
  });
}

export function usePlatformUsers(search?: string, enabled = true) {
  return useQuery({
    queryKey: ["platform", "users", search ?? ""],
    enabled,
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<PlatformUser>>("/platform/users/", {
        params: search ? { search } : undefined,
      });
      return data;
    },
  });
}

export function usePlatformWorkspaces(search?: string, enabled = true) {
  return useQuery({
    queryKey: ["platform", "workspaces", search ?? ""],
    enabled,
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<PlatformWorkspace>>(
        "/platform/workspaces/",
        { params: search ? { search } : undefined }
      );
      return data;
    },
  });
}

export function usePlatformAuditLogs(enabled = true) {
  return useQuery({
    queryKey: ["platform", "audit-logs"],
    enabled,
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<WorkspaceActivityItem>>(
        "/platform/audit-logs/"
      );
      return data;
    },
  });
}

export function useToggleUserSuspension() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({
      userId,
      suspend,
      reason,
    }: {
      userId: string;
      suspend: boolean;
      reason?: string;
    }) => {
      const action = suspend ? "suspend" : "reactivate";
      const { data } = await api.post<PlatformUser>(
        `/platform/users/${userId}/${action}/`,
        suspend ? { reason: reason ?? "" } : undefined
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["platform"] });
    },
  });
}

export function useToggleWorkspaceSuspension() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({
      workspaceId,
      suspend,
      reason,
    }: {
      workspaceId: string;
      suspend: boolean;
      reason?: string;
    }) => {
      const action = suspend ? "suspend" : "reactivate";
      const { data } = await api.post<PlatformWorkspace>(
        `/platform/workspaces/${workspaceId}/${action}/`,
        suspend ? { reason: reason ?? "" } : undefined
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["platform"] });
    },
  });
}
