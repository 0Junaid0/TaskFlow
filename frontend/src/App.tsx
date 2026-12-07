import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AppLayout } from "@/components/layout/AppLayout";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { AcceptInvitationPage } from "@/pages/AcceptInvitationPage";
import { AIAssistantPage } from "@/pages/AIAssistantPage";
import { AnalyticsPage } from "@/pages/AnalyticsPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { ForgotPasswordPage } from "@/pages/ForgotPasswordPage";
import { LandingPage } from "@/pages/LandingPage";
import { LoginPage } from "@/pages/LoginPage";
import { NotificationsPage } from "@/pages/NotificationsPage";
import { PersonalProjectsPage } from "@/pages/PersonalProjectsPage";
import { PlatformAdminPage } from "@/pages/PlatformAdminPage";
import { ProfilePage } from "@/pages/ProfilePage";
import { ProjectCalendarPage } from "@/pages/ProjectCalendarPage";
import { ProjectKanbanPage } from "@/pages/ProjectKanbanPage";
import { ProjectListPage } from "@/pages/ProjectListPage";
import { ProjectOverviewPage } from "@/pages/ProjectOverviewPage";
import { ProjectsPage } from "@/pages/ProjectsPage";
import { ProjectTimelinePage } from "@/pages/ProjectTimelinePage";
import { RegisterPage } from "@/pages/RegisterPage";
import { ResetPasswordPage } from "@/pages/ResetPasswordPage";
import { TaskDetailPage } from "@/pages/TaskDetailPage";
import { VerifyEmailPage } from "@/pages/VerifyEmailPage";
import { WorkspaceSettingsPage } from "@/pages/WorkspaceSettingsPage";
import { WorkspacesPage } from "@/pages/WorkspacesPage";
import { useUiStore } from "@/stores/uiStore";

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

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeSync />
      <BrowserRouter>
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
              <Route path="/workspaces/:workspaceId/settings" element={<WorkspaceSettingsPage />} />
              <Route path="/notifications" element={<NotificationsPage />} />
              <Route path="/profile" element={<ProfilePage />} />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
