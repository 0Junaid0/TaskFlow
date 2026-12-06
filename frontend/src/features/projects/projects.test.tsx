import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import { ProjectsPage } from "@/pages/ProjectsPage";
import { useWorkspaceStore } from "@/stores/workspaceStore";

function renderProjects() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <ProjectsPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("ProjectsPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    useWorkspaceStore.getState().setActiveWorkspaceId("ws-1");
  });

  it("renders workspace projects and validates project creation", async () => {
    vi.spyOn(api, "get").mockImplementation(async (url: string) => {
      if (url === "/workspaces/ws-1/") {
        return {
          data: {
            id: "ws-1",
            name: "Core Eng",
            slug: "core-eng",
            description: "",
            is_archived: false,
            archived_at: null,
            settings: {},
            current_user_role: "owner",
            member_count: 2,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-01-01T00:00:00Z",
          },
        };
      }
      if (url === "/workspaces/ws-1/projects/") {
        return {
          data: {
            count: 1,
            next: null,
            previous: null,
            results: [
              {
                id: "proj-1",
                workspace_id: "ws-1",
                name: "API v2 Migration",
                key: "API",
                description: "Upgrade REST endpoints",
                status: "active",
                priority: "high",
                manager: null,
                start_date: "2026-05-01",
                deadline: "2026-06-01",
                progress: 65,
                archived_at: null,
                member_count: 4,
                created_at: "2026-01-01T00:00:00Z",
                updated_at: "2026-01-01T00:00:00Z",
              },
            ],
          },
        };
      }
      return { data: { count: 0, next: null, previous: null, results: [] } };
    });

    renderProjects();

    await waitFor(() => {
      expect(screen.getByText("API v2 Migration")).toBeInTheDocument();
      expect(screen.getByText("65%")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /new project/i }));
    fireEvent.click(screen.getByRole("button", { name: /create project/i }));

    await waitFor(() => {
      expect(screen.getByText(/project name is required/i)).toBeInTheDocument();
    });
  });
});
