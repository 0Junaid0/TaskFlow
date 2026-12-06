import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { api } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import type {
  NotificationItem,
  NotificationPreferences,
  TaskAttachment,
  TaskComment,
} from "@/types/collaboration";
import type { PaginatedResponse } from "@/types/workspace";

export const collabKeys = {
  comments: (taskId: string) => ["comments", taskId] as const,
  attachments: (taskId: string) => ["attachments", taskId] as const,
  notifications: (isRead?: boolean) => ["notifications", "list", isRead ?? "all"] as const,
  unreadCount: ["notifications", "unread-count"] as const,
  preferences: ["notifications", "preferences"] as const,
};

export function useTaskComments(taskId: string | undefined) {
  return useQuery({
    queryKey: collabKeys.comments(taskId ?? ""),
    enabled: Boolean(taskId),
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<TaskComment>>(`/tasks/${taskId}/comments/`);
      return data;
    },
  });
}

export function useCreateComment(taskId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: string) => {
      const { data } = await api.post<TaskComment>(`/tasks/${taskId}/comments/`, { body });
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: collabKeys.comments(taskId) });
    },
  });
}

export function useDeleteComment(taskId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (commentId: string) => {
      await api.delete(`/collaboration/comments/${commentId}/`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: collabKeys.comments(taskId) });
    },
  });
}

export function useTaskAttachments(taskId: string | undefined) {
  return useQuery({
    queryKey: collabKeys.attachments(taskId ?? ""),
    enabled: Boolean(taskId),
    queryFn: async () => {
      const { data } = await api.get<PaginatedResponse<TaskAttachment>>(
        `/tasks/${taskId}/attachments/`
      );
      return data;
    },
  });
}

export function useUploadAttachment(taskId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (file: File) => {
      const formData = new FormData();
      formData.append("file", file);
      const { data } = await api.post<TaskAttachment>(`/tasks/${taskId}/attachments/`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: collabKeys.attachments(taskId) });
    },
  });
}

export function useDeleteAttachment(taskId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (attachmentId: string) => {
      await api.delete(`/collaboration/attachments/${attachmentId}/`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: collabKeys.attachments(taskId) });
    },
  });
}

export function useNotifications(isRead?: boolean) {
  return useQuery({
    queryKey: collabKeys.notifications(isRead),
    queryFn: async () => {
      const params = isRead !== undefined ? { is_read: isRead } : undefined;
      const { data } = await api.get<PaginatedResponse<NotificationItem>>("/notifications/", {
        params,
      });
      return data;
    },
  });
}

export function useUnreadNotificationCount() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  return useQuery({
    queryKey: collabKeys.unreadCount,
    enabled: isAuthenticated,
    refetchInterval: 30_000,
    queryFn: async () => {
      const { data } = await api.get<{ unread_count: number }>("/notifications/unread-count/");
      return data.unread_count;
    },
  });
}

export function useMarkNotificationRead() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (notificationId: string) => {
      const { data } = await api.post<NotificationItem>(`/notifications/${notificationId}/read/`);
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });
}

export function useMarkAllNotificationsRead() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post<{ marked_read: number }>("/notifications/read-all/");
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });
}

export function useNotificationPreferences() {
  return useQuery({
    queryKey: collabKeys.preferences,
    queryFn: async () => {
      const { data } = await api.get<NotificationPreferences>("/notifications/preferences/");
      return data;
    },
  });
}

export function useUpdateNotificationPreferences() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: Partial<NotificationPreferences>) => {
      const { data } = await api.patch<NotificationPreferences>(
        "/notifications/preferences/",
        payload
      );
      return data;
    },
    onSuccess: (prefs) => {
      queryClient.setQueryData(collabKeys.preferences, prefs);
    },
  });
}

export function useNotificationsSocket() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const queryClient = useQueryClient();

  useEffect(() => {
    if (!accessToken || typeof WebSocket === "undefined") return;
    const base =
      import.meta.env.VITE_WS_BASE_URL ||
      `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}/ws`;
    const ws = new WebSocket(`${base}/notifications/?token=${encodeURIComponent(accessToken)}`);

    ws.onmessage = () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    };

    return () => {
      ws.close();
    };
  }, [accessToken, queryClient]);
}
