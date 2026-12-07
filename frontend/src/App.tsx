import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Suspense, lazy, useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AppLayout } from "@/components/layout/AppLayout";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { LandingPage } from "@/pages/LandingPage";
import { useUiStore } from "@/stores/uiStore";

const AcceptInvitationPage = lazy(() =>
  import("@/pages/AcceptInvitationPage").then((m) => ({ default: m.AcceptInvitationPage }))
);
const AIAssistantPage = lazy(() =>
  import("@/pages/AIAssistantPage").then((m) => ({ default: m.AIAssistantPage }))
);
const AnalyticsPage = lazy(() =>
  import("@/pages/AnalyticsPage").then((m) => ({ default: m.AnalyticsPage }))
);
const DashboardPage = lazy(() =>
  import("@/pages/DashboardPage").then((m) => ({ default: m.DashboardPage }))
);
const ForgotPasswordPage = lazy(() =>
  import("@/pages/ForgotPasswordPage").then((m) => ({ default: m.ForgotPasswordPage }))
);
const LoginPage = lazy(() => import("@/pages/LoginPage").then((m) => ({ default: m.LoginPage })));
const NotificationsPage = lazy(() =>
  import("@/pages/NotificationsPage").then((m) => ({ default: m.NotificationsPage }))
);
const PersonalProjectsPage = lazy(() =>
  import("@/pages/PersonalProjectsPage").then((m) => ({ default: m.PersonalProjectsPage }))
);
const PlatformAdminPage = lazy(() =>
  import("@/pages/PlatformAdminPage").then((m) => ({ default: m.PlatformAdminPage }))
);
const ProfilePage = lazy(() =>
  import("@/pages/ProfilePage").then((m) => ({ default: m.ProfilePage }))
);
const ProjectCalendarPage = lazy(() =>
  import("@/pages/ProjectCalendarPage").then((m) => ({ default: m.ProjectCalendarPage }))
);
const ProjectKanbanPage = lazy(() =>
  import("@/pages/ProjectKanbanPage").then((m) => ({ default: m.ProjectKanbanPage }))
);
const ProjectListPage = lazy(() =>
  import("@/pages/ProjectListPage").then((m) => ({ default: m.ProjectListPage }))
);
const ProjectOverviewPage = lazy(() =>
  import("@/pages/ProjectOverviewPage").then((m) => ({ default: m.ProjectOverviewPage }))
);
const ProjectsPage = lazy(() =>
  import("@/pages/ProjectsPage").then((m) => ({ default: m.ProjectsPage }))
);
const ProjectTimelinePage = lazy(() =>
  import("@/pages/ProjectTimelinePage").then((m) => ({ default: m.ProjectTimelinePage }))
);
const RegisterPage = lazy(() =>
  import("@/pages/RegisterPage").then((m) => ({ default: m.RegisterPage }))
);
const ResetPasswordPage = lazy(() =>
  import("@/pages/ResetPasswordPage").then((m) => ({ default: m.ResetPasswordPage }))
);
const TaskDetailPage = lazy(() =>
  import("@/pages/TaskDetailPage").then((m) => ({ default: m.TaskDetailPage }))
);
const VerifyEmailPage = lazy(() =>
  import("@/pages/VerifyEmailPage").then((m) => ({ default: m.VerifyEmailPage }))
);
const WorkspaceSettingsPage = lazy(() =>
  import("@/pages/WorkspaceSettingsPage").then((m) => ({ default: m.WorkspaceSettingsPage }))
);
const WorkspacesPage = lazy(() =>
  import("@/pages/WorkspacesPage").then((m) => ({ default: m.WorkspacesPage }))
);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function ThemeSync() {
  const theme = useUiStore((s) => s.theme);
  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);
  return null;
}

function PageLoader() {
  return (
    <div className="p-6 max-w-4xl mx-auto">
      <div className="h-32 rounded-lg bg-muted/40 animate-pulse" />
    </div>
  );
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeSync />
      <BrowserRouter>
        <Suspense fallback={<PageLoader />}>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/reset-password" element={<ResetPasswordPage />} />
            <Route path="/verify-email" element={<VerifyEmailPage />} />
            <Route path="/invitations/accept" element={<AcceptInvitationPage />} />

            <Route element={<ProtectedRoute />}>
              <Route element={<AppLayout />}>
                <Route path="/dashboard" element={<DashboardPage />} />
                <Route path="/personal" element={<PersonalProjectsPage />} />
                <Route path="/platform-admin" element={<PlatformAdminPage />} />
                <Route path="/projects" element={<ProjectsPage />} />
                <Route path="/projects/:projectId" element={<ProjectOverviewPage />} />
                <Route path="/projects/:projectId/board" element={<ProjectKanbanPage />} />
                <Route path="/projects/:projectId/list" element={<ProjectListPage />} />
                <Route path="/projects/:projectId/calendar" element={<ProjectCalendarPage />} />
                <Route path="/projects/:projectId/timeline" element={<ProjectTimelinePage />} />
                <Route path="/tasks/:taskId" element={<TaskDetailPage />} />
                <Route path="/analytics" element={<AnalyticsPage />} />
                <Route path="/ai" element={<AIAssistantPage />} />
                <Route path="/workspaces" element={<WorkspacesPage />} />
                <Route
                  path="/workspaces/:workspaceId/settings"
                  element={<WorkspaceSettingsPage />}
                />
                <Route path="/notifications" element={<NotificationsPage />} />
                <Route path="/profile" element={<ProfilePage />} />
              </Route>
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
