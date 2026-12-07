import type { User } from "@/types/auth";

export type ProjectStatus = "planning" | "active" | "on_hold" | "completed" | "archived";
export type ProjectPriority = "low" | "medium" | "high" | "urgent";
export type ProjectMemberRole = "manager" | "contributor" | "viewer" | "guest";

export interface Project {
  id: string;
  workspace_id: string | null;
  is_personal?: boolean;
  personal_owner_id?: string | null;
  created_by_id?: string | null;
  name: string;
  key: string;
  description: string;
  status: ProjectStatus;
  priority: ProjectPriority;
  manager: User | null;
  start_date: string | null;
  deadline: string | null;
  progress: number;
  archived_at: string | null;
  member_count: number;
  created_at: string;
  updated_at: string;
}

export interface ProjectMember {
  id: string;
  project_id: string;
  user: User;
  role: ProjectMemberRole;
  workspace_role?: string | null;
  created_at: string;
}

export const PROJECT_STATUS_LABELS: Record<ProjectStatus, string> = {
  planning: "Planning",
  active: "Active",
  on_hold: "On Hold",
  completed: "Completed",
  archived: "Archived",
};

export const PROJECT_PRIORITY_LABELS: Record<ProjectPriority, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
  urgent: "Urgent",
};

export const PROJECT_MEMBER_ROLE_LABELS: Record<ProjectMemberRole, string> = {
  manager: "Project Manager",
  contributor: "Member",
  viewer: "Viewer",
  guest: "Guest",
};
