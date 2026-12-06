import type { User } from "@/types/auth";

export type WorkspaceRole = "owner" | "admin" | "project_manager" | "member" | "guest";

export interface Workspace {
  id: string;
  name: string;
  slug: string;
  description: string;
  is_archived: boolean;
  archived_at: string | null;
  settings: {
    default_task_status?: string;
    allow_guest_comments?: boolean;
    timezone?: string;
  };
  current_user_role: WorkspaceRole | null;
  member_count: number;
  created_at: string;
  updated_at: string;
}

export interface WorkspaceMember {
  id: string;
  workspace_id: string;
  user: User;
  role: WorkspaceRole;
  joined_at: string;
}

export interface WorkspaceInvitation {
  id: string;
  workspace_id: string;
  workspace_name: string;
  email: string;
  role: WorkspaceRole;
  status: "pending" | "accepted" | "rejected" | "revoked" | "expired";
  invited_by_email: string | null;
  expires_at: string;
  responded_at: string | null;
  created_at: string;
}

export interface WorkspaceActivityItem {
  id: string;
  action: string;
  target_type: string;
  target_id: string;
  actor_email: string | null;
  actor_name: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export const WORKSPACE_ROLE_LABELS: Record<WorkspaceRole, string> = {
  owner: "Owner",
  admin: "Admin",
  project_manager: "Project Manager",
  member: "Member",
  guest: "Guest",
};
