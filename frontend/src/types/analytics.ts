export interface AnalyticsSummary {
  total_projects: number;
  active_projects: number;
  completed_projects: number;
  total_tasks: number;
  completed_tasks: number;
  overdue_tasks: number;
  assigned_tasks: number;
  my_assigned_tasks: number;
  weekly_completion_rate: number;
  completed_last_7_days: number;
}

export interface WorkspaceAnalytics {
  workspace_id: string;
  summary: AnalyticsSummary;
  weekly_trend: Array<{ date: string; completed: number }>;
  tasks_by_status: Array<{ status: string; count: number }>;
  tasks_by_priority: Array<{ priority: string; count: number }>;
  project_progress: Array<{
    id: string;
    key: string;
    name: string;
    status: string;
    progress: number;
    total_tasks: number;
    completed_tasks: number;
    overdue_tasks: number;
  }>;
  team_workload: Array<{
    user_id: string;
    name: string;
    email: string;
    role: string;
    assigned_total: number;
    in_progress: number;
    completed: number;
    overdue: number;
  }>;
}
