import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import { NotificationsPage } from "@/pages/NotificationsPage";

describe("NotificationsPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders notifications, preferences and triggers mark-all-read", async () => {
    vi.spyOn(api, "get").mockImplementation(async (url: string) => {
      if (url === "/notifications/") {
        return {
          data: {
            count: 1,
            next: null,
            previous: null,
            results: [
              {
                id: "n-1",
                event_type: "user_mentioned",
                title: 'Alex mentioned you on "Fix auth"',
                message: "Please review",
                target_type: "Task",
                target_id: "t-1",
                workspace_id: "ws-1",
                actor_name: "Alex",
                is_read: false,
                read_at: null,
                created_at: "2026-01-01T00:00:00Z",
              },
            ],
          },
        };
      }
      if (url === "/notifications/preferences/") {
        return {
          data: {
            in_app_enabled: true,
            email_enabled: true,
            email_task_assigned: true,
            email_mentions: true,
            email_comments: false,
            email_deadlines: true,
          },
        };
      }
      return { data: {} };
    });

    const postSpy = vi.spyOn(api, "post").mockResolvedValue({ data: { marked_read: 1 } });

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <NotificationsPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/Alex mentioned you on "Fix auth"/i)).toBeInTheDocument();
      expect(screen.getByText(/Email when @mentioned/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /mark all as read/i }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith("/notifications/read-all/");
    });
  });
});
