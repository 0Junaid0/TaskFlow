import { Bell, Check, CheckCheck } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  useMarkAllNotificationsRead,
  useMarkNotificationRead,
  useNotificationPreferences,
  useNotifications,
  useUpdateNotificationPreferences,
} from "@/features/collaboration/api";
import { extractApiError } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { NotificationPreferences } from "@/types/collaboration";

export function NotificationsPage() {
  const [unreadOnly, setUnreadOnly] = useState(false);

  const notificationsQuery = useNotifications(unreadOnly ? false : undefined);
  const prefsQuery = useNotificationPreferences();
  const markRead = useMarkNotificationRead();
  const markAllRead = useMarkAllNotificationsRead();
  const updatePrefs = useUpdateNotificationPreferences();

  const notifications = notificationsQuery.data?.results ?? [];
  const prefs = prefsQuery.data;

  const togglePref = (key: keyof NotificationPreferences) => {
    if (!prefs) return;
    updatePrefs.mutate({ [key]: !prefs[key] });
  };

  return (
    <div className="max-w-4xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Notifications</h1>
          <p className="text-muted-foreground">
            Stay up to date with mentions, comments, task assignments, and deadlines.
          </p>
        </div>
        <Button
          size="sm"
          variant="outline"
          disabled={markAllRead.isPending}
          onClick={() => markAllRead.mutate()}
        >
          <CheckCheck className="h-4 w-4 mr-1.5" />
          Mark all as read
        </Button>
      </div>

      <div className="flex gap-2">
        <Button
          size="sm"
          variant={!unreadOnly ? "default" : "outline"}
          onClick={() => setUnreadOnly(false)}
        >
          All
        </Button>
        <Button
          size="sm"
          variant={unreadOnly ? "default" : "outline"}
          onClick={() => setUnreadOnly(true)}
        >
          Unread
        </Button>
      </div>

      {notificationsQuery.isError && (
        <Alert variant="destructive">{extractApiError(notificationsQuery.error)}</Alert>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Inbox</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {notificationsQuery.isLoading ? (
            <p className="text-sm text-muted-foreground">Loading notifications...</p>
          ) : notifications.length === 0 ? (
            <div className="py-10 text-center space-y-2 text-muted-foreground">
              <Bell className="h-7 w-7 mx-auto" />
              <p className="text-sm">You&apos;re all caught up.</p>
            </div>
          ) : (
            notifications.map((item) => (
              <div
                key={item.id}
                className={cn(
                  "flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-md border p-3 text-sm",
                  item.is_read ? "border-border opacity-75" : "border-primary/40 bg-primary/5"
                )}
              >
                <div className="space-y-0.5 min-w-0">
                  <p className="font-medium">
                    {item.target_type === "Task" && item.target_id ? (
                      <Link to={`/tasks/${item.target_id}`} className="hover:underline">
                        {item.title}
                      </Link>
                    ) : (
                      item.title
                    )}
                  </p>
                  {item.message && (
                    <p className="text-xs text-muted-foreground line-clamp-2">{item.message}</p>
                  )}
                  <p className="text-[11px] text-muted-foreground">
                    {new Date(item.created_at).toLocaleString()}
                  </p>
                </div>
                {!item.is_read && (
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => markRead.mutate(item.id)}
                    disabled={markRead.isPending}
                  >
                    <Check className="h-3.5 w-3.5 mr-1" />
                    Mark read
                  </Button>
                )}
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {prefs && (
        <Card>
          <CardHeader>
            <CardTitle>Notification preferences</CardTitle>
            <CardDescription>Choose how TaskFlow notifies you.</CardDescription>
          </CardHeader>
          <CardContent className="grid sm:grid-cols-2 gap-3 text-sm">
            {(
              [
                ["in_app_enabled", "In-app notifications"],
                ["email_enabled", "Email notifications (master switch)"],
                ["email_task_assigned", "Email when assigned to a task"],
                ["email_mentions", "Email when @mentioned"],
                ["email_comments", "Email on new comments"],
                ["email_deadlines", "Email for upcoming/overdue deadlines"],
              ] as Array<[keyof NotificationPreferences, string]>
            ).map(([key, label]) => (
              <label key={key} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={prefs[key]}
                  disabled={updatePrefs.isPending}
                  onChange={() => togglePref(key)}
                />
                <span>{label}</span>
              </label>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
