import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import { PersonalProjectsPage } from "@/pages/PersonalProjectsPage";
import { PlatformAdminPage } from "@/pages/PlatformAdminPage";
import { useAuthStore } from "@/stores/authStore";

function renderWithQuery(ui: React.ReactElement) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>
  );
}

describe("Role-Aware Frontend Experience", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    useAuthStore.getState().clearSession();
  });

  it("shows AccessDenied on PlatformAdminPage for standard users", () => {
    useAuthStore.getState().setSession(
      {
        id: "u-1",
        email: "member@example.com",
        first_name: "Regular",
        last_name: "User",
        full_name: "Regular User",
        platform_role: "standard_user",
        is_email_verified: true,
        created_at: "2026-01-01T00:00:00Z",
        profile: null,
      },
      { access: "a", refresh: "r" }
    );

    renderWithQuery(<PlatformAdminPage />);
    expect(screen.getByText(/Platform Administrator access required/i)).toBeInTheDocument();
  });

  it("renders Platform Admin metrics for platform_admin users", async () => {
    useAuthStore.getState().setSession(
      {
        id: "u-admin",
        email: "sys@example.com",
        first_name: "Sys",
        last_name: "Admin",
        full_name: "Sys Admin",
        platform_role: "platform_admin",
        is_email_verified: true,
        created_at: "2026-01-01T00:00:00Z",
        profile: null,
      },
      { access: "a", refresh: "r" }
    );

    vi.spyOn(api, "get").mockImplementation(async (url: string) => {
      if (url === "/platform/analytics/") {
        return {
          data: {
            total_users: 42,
            active_users: 40,
            suspended_users: 2,
            platform_admins: 1,
            total_workspaces: 9,
            active_workspaces: 8,
            suspended_workspaces: 1,
            total_projects: 25,
            active_projects: 18,
            total_tasks: 120,
            total_audit_events: 300,
          },
        };
      }
      return { data: { count: 0, next: null, previous: null, results: [] } };
    });

    renderWithQuery(<PlatformAdminPage />);
    await waitFor(() => {
      expect(screen.getByText("Platform Administration")).toBeInTheDocument();
      expect(screen.getByText("42")).toBeInTheDocument();
    });
  });

  it("renders PersonalProjectsPage for Individual Users", async () => {
    vi.spyOn(api, "get").mockImplementation(async (url: string) => {
      if (url === "/projects/personal/") {
        return {
          data: {
            count: 1,
            next: null,
            previous: null,
            results: [
              {
                id: "pp-1",
                workspace_id: "",
                name: "My Learning Plan",
                key: "LRN",
                description: "Private goals",
                status: "active",
                priority: "high",
                manager: null,
                start_date: null,
                deadline: null,
                progress: 40,
                archived_at: null,
                member_count: 0,
                created_at: "2026-01-01T00:00:00Z",
                updated_at: "2026-01-01T00:00:00Z",
              },
            ],
          },
        };
      }
      return {
        data: {
          workspace_id: "personal",
          summary: {
            total_projects: 1,
            active_projects: 1,
            completed_projects: 0,
            total_tasks: 5,
            completed_tasks: 2,
            overdue_tasks: 0,
            assigned_tasks: 5,
            my_assigned_tasks: 5,
            weekly_completion_rate: 40,
            completed_last_7_days: 2,
          },
          weekly_trend: [],
          tasks_by_status: [],
          tasks_by_priority: [],
          project_progress: [],
          team_workload: [],
        },
      };
    });

    renderWithQuery(<PersonalProjectsPage />);
    await waitFor(() => {
      expect(screen.getByText("My Learning Plan")).toBeInTheDocument();
      expect(screen.getByText("40%")).toBeInTheDocument();
    });
  });
});
