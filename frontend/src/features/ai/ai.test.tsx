import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import { AIAssistantPage } from "@/pages/AIAssistantPage";
import { useWorkspaceStore } from "@/stores/workspaceStore";

function renderWithClient(ui: React.ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>
  );
}

describe("AIAssistantPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    useWorkspaceStore.setState({ activeWorkspaceId: "ws-1" });
  });

  it("generates tasks for review and creates selected tasks", async () => {
    vi.spyOn(api, "get").mockImplementation(async (url: string) => {
      if (url.includes("/history/")) {
        return { data: { count: 0, results: [] } };
      }
      if (url.includes("/projects/")) {
        return {
          data: {
            count: 1,
            results: [
              {
                id: "proj-1",
                name: "Launch Pad",
                key: "LP",
                description: "Build checkout API and write tests.",
              },
            ],
          },
        };
      }
      if (url.startsWith("/workspaces")) {
        return {
          data: {
            count: 1,
            results: [{ id: "ws-1", name: "Acme", current_user_role: "owner" }],
          },
        };
      }
      return { data: { count: 0, results: [] } };
    });

    const postSpy = vi.spyOn(api, "post").mockImplementation(async (url: string) => {
      if (url.endsWith("/generate-tasks/")) {
        return {
          data: {
            id: "gen-1",
            feature: "generate_tasks",
            provider: "heuristic",
            output_data: {
              suggested_tasks: [
                {
                  title: "Build checkout API",
                  description: "Implement endpoint",
                  priority: "high",
                  estimated_hours: "4.00",
                },
              ],
            },
          },
        };
      }
      return { data: [{ id: "task-1", title: "Build checkout API" }] };
    });

    renderWithClient(<AIAssistantPage />);

    const genBtn = await screen.findByRole("button", { name: /generate suggestions/i });
    fireEvent.click(genBtn);

    expect(await screen.findByText("Build checkout API")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /create selected tasks/i }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith("/ai/projects/proj-1/apply-tasks/", {
        tasks: [
          {
            title: "Build checkout API",
            description: "Implement endpoint",
            priority: "high",
            estimated_hours: "4.00",
          },
        ],
      });
    });
    expect(await screen.findByText(/created 1 task/i)).toBeInTheDocument();
  });
});
