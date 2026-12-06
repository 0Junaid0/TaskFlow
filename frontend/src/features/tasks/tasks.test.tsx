import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import { TaskDetailPage } from "@/pages/TaskDetailPage";

describe("TaskDetailPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders task details, subtasks, dependencies and time tracking", async () => {
    vi.spyOn(api, "get").mockImplementation(async (url: string) => {
      if (url === "/tasks/task-1/") {
        return {
          data: {
            id: "task-1",
            project_id: "proj-1",
            parent_task_id: null,
            title: "Build task API",
            description: "Implement endpoints and tests",
            status: "in_progress",
            priority: "high",
            position: 0,
            reporter: null,
            assignees: [],
            labels: [],
            dependencies: [],
            subtask_count: 0,
            start_date: null,
            due_date: "2026-10-15",
            estimated_hours: "4.00",
            actual_hours: "1.50",
            completed_at: null,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-01-01T00:00:00Z",
          },
        };
      }
      if (url === "/projects/proj-1/") {
        return { data: { id: "proj-1", workspace_id: "ws-1", name: "Core", key: "COR" } };
      }
      if (url === "/workspaces/ws-1/") {
        return { data: { id: "ws-1", name: "Eng", current_user_role: "owner" } };
      }
      if (url === "/workspaces/ws-1/labels/") {
        return { data: [] };
      }
      return { data: { count: 0, next: null, previous: null, results: [] } };
    });

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/tasks/task-1"]}>
          <Routes>
            <Route path="/tasks/:taskId" element={<TaskDetailPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Build task API")).toBeInTheDocument();
      expect(screen.getByText(/Time tracking \(1\.50h logged\)/i)).toBeInTheDocument();
    });
  });
});
