import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import { WorkspacesPage } from "@/pages/WorkspacesPage";
import { useWorkspaceStore } from "@/stores/workspaceStore";

function renderWorkspaces() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <WorkspacesPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("WorkspacesPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    useWorkspaceStore.getState().setActiveWorkspaceId(null);
  });

  it("renders workspace list and validates create workspace form", async () => {
    vi.spyOn(api, "get").mockImplementation(async (url: string) => {
      if (url === "/workspaces/") {
        return {
          data: {
            count: 1,
            next: null,
            previous: null,
            results: [
              {
                id: "ws-1",
                name: "Platform Team",
                slug: "platform-team",
                description: "Core infrastructure",
                is_archived: false,
                archived_at: null,
                settings: {},
                current_user_role: "owner",
                member_count: 3,
                created_at: "2026-01-01T00:00:00Z",
                updated_at: "2026-01-01T00:00:00Z",
              },
            ],
          },
        };
      }
      return { data: { count: 0, next: null, previous: null, results: [] } };
    });

    renderWorkspaces();

    await waitFor(() => {
      expect(screen.getByText("Platform Team")).toBeInTheDocument();
      expect(screen.getByText(/Owner · 3 members/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /new workspace/i }));
    fireEvent.click(screen.getByRole("button", { name: /create workspace/i }));

    await waitFor(() => {
      expect(screen.getByText(/workspace name is required/i)).toBeInTheDocument();
    });
  });
});
