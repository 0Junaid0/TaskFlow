import type { HTMLAttributes } from "react";

import { cn } from "@/lib/utils";

interface AlertProps extends HTMLAttributes<HTMLDivElement> {
  variant?: "default" | "destructive" | "success";
}

export function Alert({ className, variant = "default", ...props }: AlertProps) {
  const styles = {
    default: "border-border bg-muted/50 text-foreground",
    destructive: "border-red-500/40 bg-red-500/10 text-red-700 dark:text-red-300",
    success: "border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  };
  return (
    <div
      role="alert"
      className={cn("rounded-md border px-4 py-3 text-sm", styles[variant], className)}
      {...props}
    />
  );
}
