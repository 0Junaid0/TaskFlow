import type { User } from "@/types/auth";

export interface TaskComment {
  id: string;
  task_id: string;
  author: User | null;
  body: string;
  mentions: User[];
  is_edited: boolean;
  created_at: string;
  updated_at: string;
}

export interface TaskAttachment {
  id: string;
  task_id: string;
  uploader: User | null;
  original_name: string;
  content_type: string;
  file_size: number;
  file_url: string | null;
  created_at: string;
}

export interface NotificationItem {
  id: string;
  event_type: string;
  title: string;
  message: string;
  target_type: string;
  target_id: string;
  workspace_id: string | null;
  actor_name: string | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface NotificationPreferences {
  in_app_enabled: boolean;
  email_enabled: boolean;
  email_task_assigned: boolean;
  email_mentions: boolean;
  email_comments: boolean;
  email_deadlines: boolean;
}
