import type { User } from "@/types/auth";

export type TaskStatus =
  | "backlog"
  | "todo"
  | "in_progress"
  | "in_review"
  | "blocked"
  | "done"
  | "cancelled";

export type TaskPriority = "low" | "medium" | "high" | "urgent";

export interface Label {
  id: string;
  workspace_id: string;
  name: string;
  color: string;
  created_at: string;
}

export interface TaskDependency {
  id: string;
  depends_on_id: string;
  depends_on_title: string;
  depends_on_status: TaskStatus;
  created_at: string;
}

export interface Task {
  id: string;
  project_id: string;
  parent_task_id: string | null;
  title: string;
  description: string;
  status: TaskStatus;
  priority: TaskPriority;
  position: number;
  reporter: User | null;
  assignees: User[];
  labels: Label[];
  dependencies: TaskDependency[];
  subtask_count: number;
  start_date: string | null;
  due_date: string | null;
  estimated_hours: string | null;
  actual_hours: string;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface TimeEntry {
  id: string;
  task_id: string;
  user: User;
  hours: string;
  logged_date: string;
  note: string;
  created_at: string;
}

export interface TaskActivityItem {
  id: string;
  action: string;
  details: Record<string, unknown>;
  actor_email: string | null;
  actor_name: string | null;
  created_at: string;
}

export const TASK_STATUS_LABELS: Record<TaskStatus, string> = {
  backlog: "Backlog",
  todo: "To Do",
  in_progress: "In Progress",
  in_review: "In Review",
  blocked: "Blocked",
  done: "Done",
  cancelled: "Cancelled",
};

export const TASK_PRIORITY_LABELS: Record<TaskPriority, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
  urgent: "Urgent",
};
