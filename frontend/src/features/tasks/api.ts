import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { projectKeys } from "@/features/projects/api";
import { api } from "@/lib/api";
import type {
  Label,
  Task,
  TaskActivityItem,
  TaskDependency,
  TaskPriority,
  TaskStatus,
  TimeEntry,
} from "@/types/task";
import type { PaginatedResponse } from "@/types/workspace";

export const taskKeys = {
  all: ["tasks"] as const,
  projectList: (projectId: string, params?: Record<string, unknown>) =>
    ["tasks", "project", projectId, params ?? {}] as const,
  detail: (taskId: string) => ["tasks", "detail", taskId] as const,
  subtasks: (projectId: string, parentTaskId: string) =>
    ["tasks", "subtasks", projectId, parentTaskId] as const,
  timeEntries: (taskId: string) => ["tasks", "timeEntries", taskId] as const,
  activity: (taskId: string) => ["tasks", "activity", taskId] as const,
  labels: (workspaceId: string) => ["labels", workspaceId] as const,
};

export function useProjectTasks(
  projectId: string | undefined,
  params?: {
    status?: string;
    priority?: string;
    assignee?: string;
    label?: string;
    parent_task?: string;
    top_level_only?: boolean;
    search?: string;
    ordering?: string;
    page?: number;
  }
) {
  return useQuery({
    queryKey: taskKeys.projectList(projectId ?? "", params),
    enabled: Boolean(projectId),
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<Task>>(`/projects/${projectId}/tasks/`, {
        params,
      });
      return data;
    },
  });
}

export function useTask(taskId: string | undefined) {
  return useQuery({
    queryKey: taskKeys.detail(taskId ?? ""),
    enabled: Boolean(taskId),
    queryFn: async () => {
      const { data } = await api.get<Task>(`/tasks/${taskId}/`);
      return data;
    },
  });
}

export function useCreateTask(projectId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: {
      title: string;
      description?: string;
      status?: TaskStatus;
      priority?: TaskPriority;
      parent_task_id?: string | null;
      start_date?: string | null;
      due_date?: string | null;
      estimated_hours?: string | null;
      assignee_ids?: string[];
      label_ids?: string[];
    }) => {
      const { data } = await api.post<Task>(`/projects/${projectId}/tasks/`, payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.all });
      queryClient.invalidateQueries({ queryKey: projectKeys.all });
    },
  });
}

export function useUpdateTask(taskId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: {
      title?: string;
      description?: string;
      status?: TaskStatus;
      priority?: TaskPriority;
      position?: number;
      start_date?: string | null;
      due_date?: string | null;
      estimated_hours?: string | null;
      assignee_ids?: string[];
      label_ids?: string[];
    }) => {
      const { data } = await api.patch<Task>(`/tasks/${taskId}/`, payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.all });
      queryClient.invalidateQueries({ queryKey: projectKeys.all });
    },
  });
}

export function usePatchAnyTask() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({
      taskId,
      payload,
    }: {
      taskId: string;
      payload: {
        title?: string;
        status?: TaskStatus;
        priority?: TaskPriority;
        position?: number;
        start_date?: string | null;
        due_date?: string | null;
      };
    }) => {
      const { data } = await api.patch<Task>(`/tasks/${taskId}/`, payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.all });
      queryClient.invalidateQueries({ queryKey: projectKeys.all });
    },
  });
}

export function useBulkOperateTasks(projectId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: {
      task_ids: string[];
      action: "update" | "delete";
      status?: TaskStatus;
      priority?: TaskPriority;
      assignee_id?: string;
    }) => {
      const { data } = await api.post<{ affected: number }>(
        `/projects/${projectId}/tasks/bulk/`,
        payload
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.all });
      queryClient.invalidateQueries({ queryKey: projectKeys.all });
    },
  });
}

export function useDeleteTask(taskId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await api.delete(`/tasks/${taskId}/`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.all });
      queryClient.invalidateQueries({ queryKey: projectKeys.all });
    },
  });
}

export function useDuplicateTask(taskId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post<Task>(`/tasks/${taskId}/duplicate/`);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.all });
      queryClient.invalidateQueries({ queryKey: projectKeys.all });
    },
  });
}

export function useAddTaskDependency(taskId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (dependsOnId: string) => {
      const { data } = await api.post<TaskDependency>(`/tasks/${taskId}/dependencies/`, {
        depends_on_id: dependsOnId,
      });
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.detail(taskId) });
      queryClient.invalidateQueries({ queryKey: taskKeys.activity(taskId) });
    },
  });
}

export function useRemoveTaskDependency(taskId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (dependencyId: string) => {
      await api.delete(`/tasks/${taskId}/dependencies/${dependencyId}/`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.detail(taskId) });
    },
  });
}

export function useTaskTimeEntries(taskId: string | undefined) {
  return useQuery({
    queryKey: taskKeys.timeEntries(taskId ?? ""),
    enabled: Boolean(taskId),
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<TimeEntry>>(
        `/tasks/${taskId}/time-entries/`
      );
      return data;
    },
  });
}

export function useLogTimeEntry(taskId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: { hours: string; logged_date?: string; note?: string }) => {
      const { data } = await api.post<TimeEntry>(`/tasks/${taskId}/time-entries/`, payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.timeEntries(taskId) });
      queryClient.invalidateQueries({ queryKey: taskKeys.detail(taskId) });
      queryClient.invalidateQueries({ queryKey: taskKeys.activity(taskId) });
    },
  });
}

export function useDeleteTimeEntry(taskId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (entryId: string) => {
      await api.delete(`/tasks/${taskId}/time-entries/${entryId}/`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.timeEntries(taskId) });
      queryClient.invalidateQueries({ queryKey: taskKeys.detail(taskId) });
    },
  });
}

export function useTaskActivity(taskId: string | undefined) {
  return useQuery({
    queryKey: taskKeys.activity(taskId ?? ""),
    enabled: Boolean(taskId),
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<TaskActivityItem>>(
        `/tasks/${taskId}/activity/`
      );
      return data;
    },
  });
}

export function useWorkspaceLabels(workspaceId: string | null | undefined) {
  return useQuery({
    queryKey: taskKeys.labels(workspaceId ?? ""),
    enabled: Boolean(workspaceId),
    queryFn: async () => {
      const { data } = await api.get<Label[]>(`/workspaces/${workspaceId}/labels/`);
      return data;
    },
  });
}

export function useCreateWorkspaceLabel(workspaceId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: { name: string; color?: string }) => {
      const { data } = await api.post<Label>(`/workspaces/${workspaceId}/labels/`, payload);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.labels(workspaceId) });
    },
  });
}
