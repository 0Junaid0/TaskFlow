import type { TaskPriority, TaskStatus } from "./task";

export type AIFeature =
  | "generate_tasks"
  | "suggest_priorities"
  | "generate_description"
  | "summarize_progress"
  | "deadline_risks"
  | "weekly_report";

export interface SuggestedTaskItem {
  title: string;
  description: string;
  priority: TaskPriority;
  estimated_hours?: string | null;
}

export interface PrioritySuggestionItem {
  task_id: string;
  title: string;
  status: TaskStatus;
  current_priority: TaskPriority;
  suggested_priority: TaskPriority;
  changed: boolean;
  reason: string;
}

export interface DeadlineRiskItem {
  task_id: string | null;
  title: string;
  severity: "high" | "medium" | "low";
  category: string;
  detail: string;
  mitigation: string;
}

export interface ProgressSummaryOutput {
  summary: string;
  metrics: {
    total_tasks: number;
    completed_tasks: number;
    in_progress_tasks: number;
    blocked_tasks: number;
    overdue_tasks: number;
    completion_rate: number;
    project_progress: number;
  };
  highlights: string[];
  recommendations: string[];
}

export interface WeeklyReportOutput {
  period_start: string;
  period_end: string;
  project_progress: number;
  hours_logged: string;
  completed_tasks: string[];
  in_progress_tasks: string[];
  upcoming_deadlines: Array<{ title: string; due_date: string | null }>;
  blockers: string[];
  markdown: string;
}

export interface AIGeneration<T = Record<string, unknown>> {
  id: string;
  workspace_id: string | null;
  project_id: string | null;
  project_name: string | null;
  user_email: string;
  user_name: string;
  feature: AIFeature;
  provider: string;
  model_name: string;
  prompt_input: Record<string, unknown>;
  output_data: T;
  status: "completed" | "failed";
  latency_ms: number;
  created_at: string;
}

export const AI_FEATURE_LABELS: Record<AIFeature, string> = {
  generate_tasks: "Generate Tasks",
  suggest_priorities: "Suggest Priorities",
  generate_description: "Task Description",
  summarize_progress: "Progress Summary",
  deadline_risks: "Deadline Risks",
  weekly_report: "Weekly Report",
};
