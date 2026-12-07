import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import { AnalyticsPage } from "@/pages/AnalyticsPage";
import { useWorkspaceStore } from "@/stores/workspaceStore";

// Recharts ResponsiveContainer needs ResizeObserver in jsdom
class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}

describe("AnalyticsPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    globalThis.ResizeObserver = ResizeObserverStub as unknown as typeof ResizeObserver;
    useWorkspaceStore.getState().setActiveWorkspaceId("ws-1");
  });

  it("renders workspace KPIs, team workload and project progress", async () => {
    vi.spyOn(api, "get").mockImplementation(async (url: string) => {
      if (url === "/analytics/workspaces/ws-1/dashboard/") {
        return {
          data: {
            workspace_id: "ws-1",
            summary: {
              total_projects: 4,
              active_projects: 3,
              completed_projects: 1,
              total_tasks: 18,
              completed_tasks: 9,
              overdue_tasks: 2,
              assigned_tasks: 14,
              my_assigned_tasks: 5,
              weekly_completion_rate: 75.0,
              completed_last_7_days: 6,
            },
            weekly_trend: [{ date: "2026-10-01", completed: 2 }],
            tasks_by_status: [{ status: "done", count: 9 }],
            tasks_by_priority: [{ priority: "high", count: 6 }],
            project_progress: [
              {
                id: "p-1",
                key: "CORE",
                name: "Core API",
                status: "active",
                progress: 60,
                total_tasks: 10,
                completed_tasks: 6,
                overdue_tasks: 1,
              },
            ],
            team_workload: [
              {
                user_id: "u-1",
                name: "Alex Admin",
                email: "alex@example.com",
                role: "admin",
                assigned_total: 7,
                in_progress: 2,
                completed: 4,
                overdue: 1,
              },
            ],
          },
        };
      }
      return { data: { count: 0, next: null, previous: null, results: [] } };
    });

    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <AnalyticsPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("75%")).toBeInTheDocument();
      expect(screen.getByText("[CORE] Core API")).toBeInTheDocument();
      expect(screen.getByText("Alex Admin")).toBeInTheDocument();
    });
  });
});
