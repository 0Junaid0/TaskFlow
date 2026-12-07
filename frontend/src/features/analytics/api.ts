import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { WorkspaceAnalytics } from "@/types/analytics";

export function usePersonalAnalytics() {
  return useQuery({
    queryKey: ["analytics", "personal"],
    queryFn: async () => {
      const { data } = await api.get<WorkspaceAnalytics>("/analytics/personal/dashboard/");
      return data;
    },
  });
}

export function useWorkspaceAnalytics(
  workspaceId: string | null | undefined,
  projectId?: string
) {
  return useQuery({
    queryKey: ["analytics", "workspace", workspaceId ?? "", projectId ?? "all"],
    enabled: Boolean(workspaceId),
    queryFn: async () => {
      const params = projectId ? { project_id: projectId } : undefined;
      const { data } = await api.get<WorkspaceAnalytics>(
        `/analytics/workspaces/${workspaceId}/dashboard/`,
        { params }
      );
      return data;
    },
  });
}
