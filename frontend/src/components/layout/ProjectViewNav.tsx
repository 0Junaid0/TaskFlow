import { ArrowLeft, Calendar, GanttChart, Kanban, LayoutList, Settings2 } from "lucide-react";
import { Link, NavLink } from "react-router-dom";

import { useProject } from "@/features/projects/api";
import { cn } from "@/lib/utils";
import { PROJECT_STATUS_LABELS } from "@/types/project";

interface ProjectViewNavProps {
  projectId: string;
}

export function ProjectViewNav({ projectId }: ProjectViewNavProps) {
  const projectQuery = useProject(projectId);
  const project = projectQuery.data;

  const tabs = [
    { to: `/projects/${projectId}`, label: "Overview", icon: Settings2, end: true },
    { to: `/projects/${projectId}/board`, label: "Kanban", icon: Kanban, end: false },
    { to: `/projects/${projectId}/list`, label: "List", icon: LayoutList, end: false },
    { to: `/projects/${projectId}/calendar`, label: "Calendar", icon: Calendar, end: false },
    { to: `/projects/${projectId}/timeline`, label: "Timeline", icon: GanttChart, end: false },
  ];

  return (
    <div className="space-y-3 border-b border-border pb-3">
      <Link
        to="/projects"
        className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to projects
      </Link>

      {project && (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="text-xs font-mono text-muted-foreground">{project.key}</span>
            <h1 className="text-2xl font-bold tracking-tight">{project.name}</h1>
          </div>
          <div className="flex items-center gap-3 text-xs">
            <span className="text-muted-foreground">{project.progress}% complete</span>
            <span className="rounded-full bg-primary/10 text-primary px-3 py-1 font-semibold">
              {PROJECT_STATUS_LABELS[project.status]}
            </span>
          </div>
        </div>
      )}

      <nav className="flex flex-wrap gap-1 pt-1" aria-label="Project views">
        {tabs.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              cn(
                "inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-colors",
                isActive
                  ? "bg-primary text-primary-foreground"
                  : "text-muted-foreground hover:bg-muted hover:text-foreground"
              )
            }
          >
            <Icon className="h-4 w-4" />
            {label}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
