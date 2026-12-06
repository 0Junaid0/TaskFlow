import { Layers, Moon, Sun } from "lucide-react";
import { Link } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { useAuthStore } from "@/stores/authStore";
import { useUiStore } from "@/stores/uiStore";

export function LandingPage() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const theme = useUiStore((s) => s.theme);
  const toggleTheme = useUiStore((s) => s.toggleTheme);

  return (
    <div className="min-h-screen flex flex-col">
      <header className="border-b border-border px-6 h-16 flex items-center justify-between">
        <Link to="/" className="flex items-center gap-2 font-semibold text-lg">
          <Layers className="h-5 w-5 text-primary" />
          <span>TaskFlow</span>
        </Link>
        <div className="flex items-center gap-3">
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Toggle theme"
            onClick={toggleTheme}
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </Button>
          {isAuthenticated ? (
            <Link to="/dashboard">
              <Button size="sm">Open Dashboard</Button>
            </Link>
          ) : (
            <>
              <Link to="/login">
                <Button variant="ghost" size="sm">
                  Sign in
                </Button>
              </Link>
              <Link to="/register">
                <Button size="sm">Get started</Button>
              </Link>
            </>
          )}
        </div>
      </header>

      <main className="flex-1 flex flex-col items-center justify-center p-6 text-center">
        <div className="max-w-2xl space-y-6">
          <span className="inline-block rounded-full bg-primary/10 px-3 py-1 text-xs font-semibold text-primary">
            TaskFlow SaaS
          </span>
          <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">
            Plan smarter. Collaborate better. Deliver faster.
          </h1>
          <p className="text-muted-foreground text-lg">
            Multi-tenant project management workspace for modern engineering and product teams.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <Link to={isAuthenticated ? "/dashboard" : "/register"}>
              <Button size="lg">
                {isAuthenticated ? "Go to Dashboard" : "Create free account"}
              </Button>
            </Link>
            {!isAuthenticated && (
              <Link to="/login">
                <Button size="lg" variant="outline">
                  Sign in
                </Button>
              </Link>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
