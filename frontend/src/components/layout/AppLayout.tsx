import {
  BarChart3,
  Bell,
  Building2,
  FolderKanban,
  FolderLock,
  LayoutDashboard,
  Layers,
  LogOut,
  Menu,
  Moon,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  User as UserIcon,
} from "lucide-react";
import { useEffect, useMemo } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { useCurrentUser, useLogout } from "@/features/auth/api";
import { useNotificationsSocket, useUnreadNotificationCount } from "@/features/collaboration/api";
import { useWorkspaces } from "@/features/workspaces/api";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/stores/authStore";
import { useUiStore } from "@/stores/uiStore";
import { useWorkspaceStore } from "@/stores/workspaceStore";
import { WORKSPACE_ROLE_LABELS } from "@/types/workspace";

export function AppLayout() {
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const theme = useUiStore((s) => s.theme);
  const sidebarCollapsed = useUiStore((s) => s.sidebarCollapsed);
  const toggleTheme = useUiStore((s) => s.toggleTheme);
  const toggleSidebar = useUiStore((s) => s.toggleSidebar);

  const activeWorkspaceId = useWorkspaceStore((s) => s.activeWorkspaceId);
  const setActiveWorkspaceId = useWorkspaceStore((s) => s.setActiveWorkspaceId);

  useCurrentUser();
  useNotificationsSocket();
  const unreadQuery = useUnreadNotificationCount();
  const unreadCount = unreadQuery.data ?? 0;
  const workspacesQuery = useWorkspaces({ is_archived: false });
  const workspaces = useMemo(
    () => workspacesQuery.data?.results ?? [],
    [workspacesQuery.data?.results]
  );
  const logout = useLogout();

  useEffect(() => {
    if (workspaces.length > 0 && !workspaces.some((w) => w.id === activeWorkspaceId)) {
      setActiveWorkspaceId(workspaces[0].id);
    }
  }, [workspaces, activeWorkspaceId, setActiveWorkspaceId]);

  const handleLogout = async () => {
    await logout.mutateAsync();
    setActiveWorkspaceId(null);
    navigate("/login", { replace: true });
  };

  const activeWorkspace = useMemo(
    () => workspaces.find((w) => w.id === activeWorkspaceId) ?? null,
    [workspaces, activeWorkspaceId]
  );
  const activeRole = activeWorkspace?.current_user_role ?? null;
  const isGuest = activeRole === "guest";
  const isAdminOrOwner = activeRole === "owner" || activeRole === "admin";
  const isPlatformAdmin = user?.platform_role === "platform_admin";

  const navItems = [
    { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
    { to: "/personal", label: "Personal", icon: FolderLock },
    { to: "/projects", label: "Projects", icon: FolderKanban },
    ...(!isGuest ? [{ to: "/analytics", label: "Analytics", icon: BarChart3 }] : []),
    ...(!isGuest ? [{ to: "/ai", label: "AI Assistant", icon: Sparkles }] : []),
    { to: "/workspaces", label: "Workspaces", icon: Building2 },
    { to: "/notifications", label: "Notifications", icon: Bell },
    ...(activeWorkspaceId && isAdminOrOwner
      ? [
          {
            to: `/workspaces/${activeWorkspaceId}/settings`,
            label: "Workspace Settings",
            icon: Settings,
          },
        ]
      : []),
    ...(isPlatformAdmin
      ? [{ to: "/platform-admin", label: "Platform Admin", icon: ShieldCheck }]
      : []),
    { to: "/profile", label: "Profile", icon: UserIcon },
  ];

  return (
    <div className="min-h-screen flex bg-background text-foreground">
      <aside
        className={cn(
          "border-r border-border bg-muted/20 transition-all duration-200 flex flex-col",
          sidebarCollapsed ? "w-16" : "w-60"
        )}
      >
        <div className="h-14 flex items-center justify-between px-4 border-b border-border">
          <Link to="/dashboard" className="flex items-center gap-2 font-semibold truncate">
            <Layers className="h-5 w-5 text-primary shrink-0" />
            {!sidebarCollapsed && <span>TaskFlow</span>}
          </Link>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Toggle sidebar"
            onClick={toggleSidebar}
          >
            <Menu className="h-4 w-4" />
          </Button>
        </div>

        <nav className="flex-1 p-2 space-y-1">
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                )
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!sidebarCollapsed && <span className="truncate">{label}</span>}
            </NavLink>
          ))}
        </nav>

        <div className="p-2 border-t border-border">
          <Button
            type="button"
            variant="ghost"
            className="w-full justify-start gap-3 text-muted-foreground"
            onClick={handleLogout}
            disabled={logout.isPending}
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {!sidebarCollapsed && <span>Sign out</span>}
          </Button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 border-b border-border px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2 min-w-0">
            {workspaces.length > 0 ? (
              <>
                <select
                  aria-label="Active workspace"
                  value={activeWorkspaceId ?? ""}
                  onChange={(e) => setActiveWorkspaceId(e.target.value)}
                  className="h-9 max-w-xs rounded-md border border-border bg-background px-3 text-sm font-medium truncate"
                >
                  {workspaces.map((ws) => (
                    <option key={ws.id} value={ws.id}>
                      {ws.name}
                    </option>
                  ))}
                </select>
                {activeRole && (
                  <span className="hidden md:inline-block rounded-full bg-muted px-2.5 py-0.5 text-xs font-medium text-muted-foreground">
                    {WORKSPACE_ROLE_LABELS[activeRole]}
                  </span>
                )}
              </>
            ) : (
              <Link to="/workspaces" className="text-sm text-primary hover:underline">
                Create your first workspace
              </Link>
            )}
          </div>

          <div className="flex items-center gap-3">
            <Link
              to="/notifications"
              aria-label="Notifications"
              className="relative inline-flex items-center justify-center h-9 w-9 rounded-md hover:bg-muted"
            >
              <Bell className="h-4 w-4" />
              {unreadCount > 0 && (
                <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] rounded-full bg-red-600 text-white text-[10px] font-semibold flex items-center justify-center px-1">
                  {unreadCount > 99 ? "99+" : unreadCount}
                </span>
              )}
            </Link>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label="Toggle theme"
              onClick={toggleTheme}
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
            <Link
              to="/profile"
              className="flex items-center gap-2 text-sm font-medium hover:underline"
            >
              {user?.profile?.avatar_url ? (
                <img
                  src={user.profile.avatar_url}
                  alt={user.full_name || user.email}
                  className="h-7 w-7 rounded-full object-cover border border-border"
                />
              ) : (
                <span className="h-7 w-7 rounded-full bg-primary/10 text-primary flex items-center justify-center text-xs font-semibold">
                  {(user?.first_name?.[0] || user?.email?.[0] || "U").toUpperCase()}
                </span>
              )}
              <span className="hidden sm:inline">{user?.full_name || user?.email}</span>
            </Link>
          </div>
        </header>

        <main className="flex-1 p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
