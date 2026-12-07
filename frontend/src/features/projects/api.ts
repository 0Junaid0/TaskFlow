import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type {
  Project,
  ProjectMember,
  ProjectMemberRole,
  ProjectPriority,
  ProjectStatus,
} from "@/types/project";
import type { PaginatedResponse, WorkspaceActivityItem } from "@/types/workspace";

export const projectKeys = {
  all: ["projects"] as const,
  list: (
    workspaceId: string,
    params?: {
      status?: string;
      priority?: string;
      search?: string;
      include_archived?: boolean;
      ordering?: string;
    }
  ) => ["projects", "list", workspaceId, params ?? {}] as const,
  detail: (projectId: string) => ["projects", "detail", projectId] as const,
  members: (projectId: string) => ["projects", "members", projectId] as const,
  activity: (projectId: string) => ["projects", "activity", projectId] as const,
};

export function useWorkspaceProjects(
  workspaceId: string | null | undefined,
  params?: {
    status?: string;
    priority?: string;
    search?: string;
    include_archived?: boolean;
    ordering?: string;
  }
) {
  return useQuery({
    queryKey: projectKeys.list(workspaceId ?? "", params),
    enabled: Boolean(workspaceId),
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<Project>>(
        `/workspaces/${workspaceId}/projects/`,
        { params }
      );
      return data;
    },
  });
}

export function useProject(projectId: string | undefined) {
  return useQuery({
    queryKey: projectKeys.detail(projectId ?? ""),
    enabled: Boolean(projectId),
    queryFn: async () => {
      const { data } = await api.get<Project>(`/projects/${projectId}/`);
      return data;
    },
  });
}

export function useCreateProject(workspaceId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: {
      name: string;
      key?: string;
      description?: string;
      status?: ProjectStatus;
      priority?: ProjectPriority;
      manager_id?: string | null;
      start_date?: string | null;
      deadline?: string | null;
    }) => {
      const { data } = await api.post<Project>(`/workspaces/${workspaceId}/projects/`, payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: projectKeys.all });
    },
  });
}

export function useUpdateProject(projectId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: {
      name?: string;
      description?: string;
      status?: ProjectStatus;
      priority?: ProjectPriority;
      manager_id?: string | null;
      start_date?: string | null;
      deadline?: string | null;
      progress?: number;
    }) => {
      const { data } = await api.patch<Project>(`/projects/${projectId}/`, payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: projectKeys.all });
    },
  });
}

export function useArchiveProject(projectId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (archive: boolean) => {
      const action = archive ? "archive" : "unarchive";
      const { data } = await api.post<Project>(`/projects/${projectId}/${action}/`);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: projectKeys.all });
    },
  });
}

export function useDeleteProject(projectId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (confirmName: string) => {
      await api.delete(`/projects/${projectId}/`, {
        data: { confirm_name: confirmName },
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: projectKeys.all });
    },
  });
}

export function useProjectMembers(projectId: string | undefined) {
  return useQuery({
    queryKey: projectKeys.members(projectId ?? ""),
    enabled: Boolean(projectId),
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<ProjectMember>>(
        `/projects/${projectId}/members/`
      );
      return data;
    },
  });
}

export function useAddProjectMember(projectId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: { user_id: string; role: ProjectMemberRole }) => {
      const { data } = await api.post<ProjectMember>(`/projects/${projectId}/members/`, payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: projectKeys.members(projectId) });
      queryClient.invalidateQueries({ queryKey: projectKeys.detail(projectId) });
      queryClient.invalidateQueries({ queryKey: projectKeys.activity(projectId) });
    },
  });
}

export function useUpdateProjectMemberRole(projectId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ memberId, role }: { memberId: string; role: ProjectMemberRole }) => {
      const { data } = await api.patch<ProjectMember>(
        `/projects/${projectId}/members/${memberId}/`,
        { role }
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: projectKeys.members(projectId) });
      queryClient.invalidateQueries({ queryKey: projectKeys.activity(projectId) });
    },
  });
}

export function useRemoveProjectMember(projectId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (memberId: string) => {
      await api.delete(`/projects/${projectId}/members/${memberId}/`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: projectKeys.members(projectId) });
      queryClient.invalidateQueries({ queryKey: projectKeys.detail(projectId) });
      queryClient.invalidateQueries({ queryKey: projectKeys.activity(projectId) });
    },
  });
}

export function usePersonalProjects(params?: { search?: string; status?: string }) {
  return useQuery({
    queryKey: ["projects", "personal", params ?? {}],
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<Project>>("/projects/personal/", {
        params,
      });
      return data;
    },
  });
}

export function useCreatePersonalProject() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: {
      name: string;
      key?: string;
      description?: string;
      priority?: ProjectPriority;
    }) => {
      const { data } = await api.post<Project>("/projects/personal/", payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: projectKeys.all });
      queryClient.invalidateQueries({ queryKey: ["analytics", "personal"] });
    },
  });
}

export function useProjectActivity(projectId: string | undefined) {
  return useQuery({
    queryKey: projectKeys.activity(projectId ?? ""),
    enabled: Boolean(projectId),
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<WorkspaceActivityItem>>(
        `/projects/${projectId}/activity/`
      );
      return data;
    },
  });
}
