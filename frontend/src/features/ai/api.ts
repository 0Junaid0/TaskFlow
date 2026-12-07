import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type {
  AIGeneration,
  DeadlineRiskItem,
  PrioritySuggestionItem,
  ProgressSummaryOutput,
  SuggestedTaskItem,
  WeeklyReportOutput,
} from "@/types/ai";
import type { PaginatedResponse } from "@/types/workspace";
import type { Task } from "@/types/task";

export const aiKeys = {
  projectHistory: (projectId: string) => ["ai", "history", projectId] as const,
};

export function useProjectAIHistory(projectId?: string | null) {
  return useQuery({
    queryKey: aiKeys.projectHistory(projectId ?? ""),
    enabled: Boolean(projectId),
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<AIGeneration>>(
        `/ai/projects/${projectId}/history/`
      );
      return data;
    },
  });
}

export function useGenerateTasks(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (payload: { description?: string; max_tasks?: number }) => {
      const { data } = await api.post<AIGeneration<{ suggested_tasks: SuggestedTaskItem[] }>>(
        `/ai/projects/${projectId}/generate-tasks/`,
        payload
      );
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: aiKeys.projectHistory(projectId) });
    },
  });
}

export function useApplyGeneratedTasks(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (tasks: SuggestedTaskItem[]) => {
      const { data } = await api.post<Task[]>(`/ai/projects/${projectId}/apply-tasks/`, { tasks });
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["tasks", "list", projectId] });
      qc.invalidateQueries({ queryKey: ["projects", "detail", projectId] });
    },
  });
}

export function useSuggestPriorities(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post<AIGeneration<{ suggestions: PrioritySuggestionItem[] }>>(
        `/ai/projects/${projectId}/suggest-priorities/`
      );
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: aiKeys.projectHistory(projectId) });
    },
  });
}

export function useGenerateDescription(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (payload: { title: string; context?: string }) => {
      const { data } = await api.post<AIGeneration<{ title: string; description: string }>>(
        `/ai/projects/${projectId}/generate-description/`,
        payload
      );
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: aiKeys.projectHistory(projectId) });
    },
  });
}

export function useSummarizeProgress(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post<AIGeneration<ProgressSummaryOutput>>(
        `/ai/projects/${projectId}/summarize-progress/`
      );
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: aiKeys.projectHistory(projectId) });
    },
  });
}

export function useDeadlineRisks(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post<
        AIGeneration<{ risk_count: number; high_risk_count: number; risks: DeadlineRiskItem[] }>
      >(`/ai/projects/${projectId}/deadline-risks/`);
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: aiKeys.projectHistory(projectId) });
    },
  });
}

export function useWeeklyReport(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post<AIGeneration<WeeklyReportOutput>>(
        `/ai/projects/${projectId}/weekly-report/`
      );
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: aiKeys.projectHistory(projectId) });
    },
  });
}
