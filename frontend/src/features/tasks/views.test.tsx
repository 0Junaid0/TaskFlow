import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import { ProjectCalendarPage } from "@/pages/ProjectCalendarPage";
import { ProjectKanbanPage } from "@/pages/ProjectKanbanPage";
import { ProjectListPage } from "@/pages/ProjectListPage";
import { ProjectTimelinePage } from "@/pages/ProjectTimelinePage";

const MOCK_TASKS = [
  {
    id: "t-1",
    project_id: "p-1",
    parent_task_id: null,
    title: "Design schema",
    description: "",
    status: "todo",
    priority: "high",
    position: 0,
    reporter: null,
    assignees: [],
    labels: [],
    dependencies: [],
    subtask_count: 0,
    start_date: "2026-10-05",
    due_date: "2026-10-12",
    estimated_hours: null,
    actual_hours: "0.00",
    completed_at: null,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  },
  {
    id: "t-2",
    project_id: "p-1",
    parent_task_id: null,
    title: "Build endpoints",
    description: "",
    status: "in_progress",
    priority: "urgent",
    position: 0,
    reporter: null,
    assignees: [],
    labels: [],
    dependencies: [
      {
        id: "dep-1",
        depends_on_id: "t-1",
        depends_on_title: "Design schema",
        depends_on_status: "todo",
        created_at: "2026-01-01T00:00:00Z",
      },
    ],
    subtask_count: 0,
    start_date: "2026-10-08",
    due_date: "2026-10-15",
    estimated_hours: null,
    actual_hours: "0.00",
    completed_at: null,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  },
];

function mockProjectApis() {
  vi.spyOn(api, "get").mockImplementation(async (url: string) => {
    if (url === "/projects/p-1/") {
      return {
        data: {
          id: "p-1",
          workspace_id: "ws-1",
          name: "Alpha",
          key: "ALP",
          status: "active",
          progress: 25,
        },
      };
    }
    if (url === "/workspaces/ws-1/") {
      return { data: { id: "ws-1", name: "Eng", current_user_role: "owner" } };
    }
    if (url === "/projects/p-1/tasks/") {
      return { data: { count: MOCK_TASKS.length, next: null, previous: null, results: MOCK_TASKS } };
    }
    return { data: { count: 0, next: null, previous: null, results: [] } };
  });
}

function renderRoute(path: string, element: React.ReactElement, routePattern: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path={routePattern} element={element} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("Project Views (Kanban, List, Calendar, Timeline)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    mockProjectApis();
  });

  it("renders Kanban columns and tasks grouped by status", async () => {
    renderRoute("/projects/p-1/board", <ProjectKanbanPage />, "/projects/:projectId/board");
    await waitFor(() => {
      expect(screen.getByText("Design schema")).toBeInTheDocument();
      expect(screen.getByText("Build endpoints")).toBeInTheDocument();
      expect(screen.getByText("In Progress")).toBeInTheDocument();
    });
  });

  it("renders List view and triggers inline status update", async () => {
    const patchSpy = vi.spyOn(api, "patch").mockResolvedValue({ data: MOCK_TASKS[0] });
    renderRoute("/projects/p-1/list", <ProjectListPage />, "/projects/:projectId/list");

    const statusSelect = await screen.findByLabelText("Status for Design schema");
    fireEvent.change(statusSelect, { target: { value: "done" } });

    await waitFor(() => {
      expect(patchSpy).toHaveBeenCalledWith("/tasks/t-1/", { status: "done" });
    });
  });

  it("switches Calendar between Month and Week modes", async () => {
    renderRoute("/projects/p-1/calendar", <ProjectCalendarPage />, "/projects/:projectId/calendar");
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Week" })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: "Week" }));
    expect(screen.getByText("Mon")).toBeInTheDocument();
  });

  it("detects scheduling conflict in Timeline when task starts before prerequisite due date", async () => {
    renderRoute("/projects/p-1/timeline", <ProjectTimelinePage />, "/projects/:projectId/timeline");
    await waitFor(() => {
      expect(
        screen.getByText(/Starts before prerequisite "Design schema" is due/i)
      ).toBeInTheDocument();
    });
  });
});
