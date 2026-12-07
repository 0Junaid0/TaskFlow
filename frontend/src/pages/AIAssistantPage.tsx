import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCopy,
  FileText,
  ListChecks,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { AccessDenied } from "@/components/AccessDenied";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  useApplyGeneratedTasks,
  useDeadlineRisks,
  useGenerateDescription,
  useGenerateTasks,
  useProjectAIHistory,
  useSuggestPriorities,
  useSummarizeProgress,
  useWeeklyReport,
} from "@/features/ai/api";
import { useWorkspaceProjects } from "@/features/projects/api";
import { useWorkspaces } from "@/features/workspaces/api";
import { extractApiError } from "@/lib/api";
import { useWorkspaceStore } from "@/stores/workspaceStore";
import { AI_FEATURE_LABELS, type AIFeature, type SuggestedTaskItem } from "@/types/ai";
import { TASK_PRIORITY_LABELS } from "@/types/task";

const TABS: Array<{ id: AIFeature; label: string }> = [
  { id: "generate_tasks", label: "Generate Tasks" },
  { id: "suggest_priorities", label: "Suggest Priorities" },
  { id: "generate_description", label: "Task Description" },
  { id: "summarize_progress", label: "Progress Summary" },
  { id: "deadline_risks", label: "Deadline Risks" },
  { id: "weekly_report", label: "Weekly Report" },
];

export function AIAssistantPage() {
  const [searchParams] = useSearchParams();
  const activeWorkspaceId = useWorkspaceStore((s) => s.activeWorkspaceId);
  const workspacesQuery = useWorkspaces({ is_archived: false });
  const activeWorkspace = (workspacesQuery.data?.results ?? []).find(
    (w) => w.id === activeWorkspaceId
  );

  const projectsQuery = useWorkspaceProjects(activeWorkspaceId ?? undefined);
  const projects = useMemo(
    () => projectsQuery.data?.results ?? [],
    [projectsQuery.data?.results]
  );

  const [selectedProjectId, setSelectedProjectId] = useState(searchParams.get("project") ?? "");
  const [activeTab, setActiveTab] = useState<AIFeature>("generate_tasks");

  // Generate Tasks state
  const [projectPrompt, setProjectPrompt] = useState("");
  const [maxTasks, setMaxTasks] = useState(6);
  const [reviewedTasks, setReviewedTasks] = useState<SuggestedTaskItem[]>([]);
  const [selectedIndices, setSelectedIndices] = useState<number[]>([]);
  const [createdBanner, setCreatedBanner] = useState("");

  // Generate Description state
  const [descTitle, setDescTitle] = useState("");
  const [descContext, setDescContext] = useState("");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (projects.length > 0 && !projects.some((p) => p.id === selectedProjectId)) {
      setSelectedProjectId(projects[0].id);
    }
  }, [projects, selectedProjectId]);

  const selectedProject = projects.find((p) => p.id === selectedProjectId);

  const generateTasks = useGenerateTasks(selectedProjectId);
  const applyTasks = useApplyGeneratedTasks(selectedProjectId);
  const suggestPriorities = useSuggestPriorities(selectedProjectId);
  const generateDescription = useGenerateDescription(selectedProjectId);
  const summarizeProgress = useSummarizeProgress(selectedProjectId);
  const deadlineRisks = useDeadlineRisks(selectedProjectId);
  const weeklyReport = useWeeklyReport(selectedProjectId);
  const historyQuery = useProjectAIHistory(selectedProjectId);

  if (activeWorkspace?.current_user_role === "guest") {
    return (
      <AccessDenied
        title="AI Assistant unavailable for Guests"
        description="Workspace contributors, managers, and owners can run AI Assistant tools."
      />
    );
  }

  const handleGenerateTasks = async () => {
    setCreatedBanner("");
    try {
      const res = await generateTasks.mutateAsync({
        description: projectPrompt || selectedProject?.description || "",
        max_tasks: maxTasks,
      });
      const items = res.output_data.suggested_tasks ?? [];
      setReviewedTasks(items);
      setSelectedIndices(items.map((_, idx) => idx));
    } catch {
      // surfaced via mutation error state
    }
  };

  const handleApplyTasks = async () => {
    const chosen = reviewedTasks.filter((_, idx) => selectedIndices.includes(idx));
    if (chosen.length === 0) return;
    try {
      const created = await applyTasks.mutateAsync(chosen);
      setCreatedBanner(`Created ${created.length} task(s) in ${selectedProject?.name ?? "project"}.`);
      setReviewedTasks([]);
      setSelectedIndices([]);
    } catch {
      // surfaced via mutation error state
    }
  };

  const copyText = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // ignore clipboard restrictions
    }
  };

  return (
    <div className="max-w-5xl space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight inline-flex items-center gap-2">
            <Sparkles className="h-6 w-6 text-primary" />
            AI Assistant
          </h1>
          <p className="text-sm text-muted-foreground">
            Generate reviewable task plans, priority recommendations, risk alerts, and weekly
            project reports grounded in live workspace data.
          </p>
        </div>

        {projects.length > 0 && (
          <div className="flex items-center gap-2">
            <Label htmlFor="ai-project-select" className="text-xs text-muted-foreground">
              Project
            </Label>
            <select
              id="ai-project-select"
              aria-label="Select project for AI Assistant"
              value={selectedProjectId}
              onChange={(e) => {
                setSelectedProjectId(e.target.value);
                setReviewedTasks([]);
                setCreatedBanner("");
              }}
              className="h-9 rounded-md border border-border bg-background px-3 text-sm"
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.key})
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {projects.length === 0 ? (
        <Alert>
          Create or join a project first to run AI Assistant tools.{" "}
          <Link to="/projects" className="underline font-medium">
            Go to Projects
          </Link>
        </Alert>
      ) : (
        <>
          <div className="flex flex-wrap gap-2 border-b border-border pb-3">
            {TABS.map((tab) => (
              <Button
                key={tab.id}
                type="button"
                size="sm"
                variant={activeTab === tab.id ? "default" : "outline"}
                onClick={() => setActiveTab(tab.id)}
              >
                {tab.label}
              </Button>
            ))}
          </div>

          {activeTab === "generate_tasks" && (
            <Card>
              <CardHeader>
                <CardTitle className="inline-flex items-center gap-2">
                  <ListChecks className="h-5 w-5" />
                  Generate tasks from project description
                </CardTitle>
                <CardDescription>
                  Suggestions are returned for your review before any tasks are created.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {generateTasks.isError && (
                  <Alert variant="destructive">{extractApiError(generateTasks.error)}</Alert>
                )}
                {applyTasks.isError && (
                  <Alert variant="destructive">{extractApiError(applyTasks.error)}</Alert>
                )}
                {createdBanner && <Alert variant="success">{createdBanner}</Alert>}

                <div className="space-y-2">
                  <Label htmlFor="ai-project-desc">Project brief / goals</Label>
                  <textarea
                    id="ai-project-desc"
                    rows={3}
                    placeholder={
                      selectedProject?.description ||
                      "Describe the deliverables, milestones, or features to break into tasks..."
                    }
                    value={projectPrompt}
                    onChange={(e) => setProjectPrompt(e.target.value)}
                    className="flex w-full rounded-md border border-border bg-background px-3 py-2 text-sm"
                  />
                </div>

                <div className="flex items-center gap-3">
                  <Label htmlFor="ai-max-tasks" className="text-xs">
                    Max tasks
                  </Label>
                  <Input
                    id="ai-max-tasks"
                    type="number"
                    min={2}
                    max={15}
                    value={maxTasks}
                    onChange={(e) => setMaxTasks(Number(e.target.value))}
                    className="w-24"
                  />
                  <Button
                    type="button"
                    disabled={generateTasks.isPending}
                    onClick={handleGenerateTasks}
                  >
                    <Sparkles className="h-4 w-4 mr-1.5" />
                    {generateTasks.isPending ? "Generating..." : "Generate suggestions"}
                  </Button>
                </div>

                {reviewedTasks.length > 0 && (
                  <div className="space-y-3 border-t border-border pt-4">
                    <div className="flex items-center justify-between">
                      <p className="text-sm font-medium">
                        Review suggested tasks ({selectedIndices.length}/{reviewedTasks.length}{" "}
                        selected)
                      </p>
                      <Button
                        type="button"
                        size="sm"
                        disabled={selectedIndices.length === 0 || applyTasks.isPending}
                        onClick={handleApplyTasks}
                      >
                        <CheckCircle2 className="h-4 w-4 mr-1.5" />
                        {applyTasks.isPending ? "Creating..." : "Create selected tasks"}
                      </Button>
                    </div>
                    <div className="space-y-2">
                      {reviewedTasks.map((item, idx) => {
                        const checked = selectedIndices.includes(idx);
                        return (
                          <label
                            key={`${item.title}-${idx}`}
                            className="flex items-start gap-3 rounded-md border border-border p-3 text-sm cursor-pointer hover:border-primary/50"
                          >
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={() =>
                                setSelectedIndices((prev) =>
                                  prev.includes(idx)
                                    ? prev.filter((i) => i !== idx)
                                    : [...prev, idx]
                                )
                              }
                              className="mt-1"
                            />
                            <div className="flex-1 min-w-0">
                              <div className="flex items-center justify-between gap-2">
                                <span className="font-medium">{item.title}</span>
                                <span className="rounded-full bg-muted px-2 py-0.5 text-xs">
                                  {TASK_PRIORITY_LABELS[item.priority]}
                                  {item.estimated_hours ? ` · ${item.estimated_hours}h` : ""}
                                </span>
                              </div>
                              <p className="text-xs text-muted-foreground mt-1">
                                {item.description}
                              </p>
                            </div>
                          </label>
                        );
                      })}
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          {activeTab === "suggest_priorities" && (
            <Card>
              <CardHeader>
                <CardTitle>Suggest task priorities</CardTitle>
                <CardDescription>
                  Analyzes due dates, blockers, and downstream dependencies across open tasks.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {suggestPriorities.isError && (
                  <Alert variant="destructive">{extractApiError(suggestPriorities.error)}</Alert>
                )}
                <Button
                  type="button"
                  disabled={suggestPriorities.isPending}
                  onClick={() => suggestPriorities.mutate()}
                >
                  {suggestPriorities.isPending ? "Analyzing..." : "Analyze task priorities"}
                </Button>

                {suggestPriorities.data && (
                  <div className="space-y-2">
                    {suggestPriorities.data.output_data.suggestions.length === 0 ? (
                      <p className="text-sm text-muted-foreground">No open tasks to analyze.</p>
                    ) : (
                      suggestPriorities.data.output_data.suggestions.map((s) => (
                        <div
                          key={s.task_id}
                          className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-md border border-border p-3 text-sm"
                        >
                          <div>
                            <Link
                              to={`/tasks/${s.task_id}`}
                              className="font-medium hover:text-primary hover:underline"
                            >
                              {s.title}
                            </Link>
                            <p className="text-xs text-muted-foreground">{s.reason}</p>
                          </div>
                          <span className="text-xs font-medium shrink-0">
                            {TASK_PRIORITY_LABELS[s.current_priority]} →{" "}
                            <strong className="text-primary">
                              {TASK_PRIORITY_LABELS[s.suggested_priority]}
                            </strong>
                          </span>
                        </div>
                      ))
                    )}
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          {activeTab === "generate_description" && (
            <Card>
              <CardHeader>
                <CardTitle className="inline-flex items-center gap-2">
                  <FileText className="h-5 w-5" />
                  Generate task description
                </CardTitle>
                <CardDescription>
                  Draft structured objectives, implementation notes, and acceptance criteria.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {generateDescription.isError && (
                  <Alert variant="destructive">{extractApiError(generateDescription.error)}</Alert>
                )}
                <div className="grid sm:grid-cols-2 gap-3">
                  <div className="space-y-1">
                    <Label htmlFor="ai-desc-title">Task title</Label>
                    <Input
                      id="ai-desc-title"
                      placeholder="e.g. Add webhook retry queue"
                      value={descTitle}
                      onChange={(e) => setDescTitle(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="ai-desc-context">Additional context (optional)</Label>
                    <Input
                      id="ai-desc-context"
                      placeholder="e.g. Exponential backoff up to 5 attempts"
                      value={descContext}
                      onChange={(e) => setDescContext(e.target.value)}
                    />
                  </div>
                </div>
                <Button
                  type="button"
                  disabled={!descTitle.trim() || generateDescription.isPending}
                  onClick={() =>
                    generateDescription.mutate({ title: descTitle, context: descContext })
                  }
                >
                  {generateDescription.isPending ? "Drafting..." : "Generate description"}
                </Button>

                {generateDescription.data && (
                  <div className="space-y-2 border-t border-border pt-4">
                    <div className="flex justify-end">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => copyText(generateDescription.data.output_data.description)}
                      >
                        <ClipboardCopy className="h-3.5 w-3.5 mr-1.5" />
                        {copied ? "Copied!" : "Copy Markdown"}
                      </Button>
                    </div>
                    <pre className="whitespace-pre-wrap rounded-md border border-border bg-muted/30 p-4 text-xs font-mono">
                      {generateDescription.data.output_data.description}
                    </pre>
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          {activeTab === "summarize_progress" && (
            <Card>
              <CardHeader>
                <CardTitle className="inline-flex items-center gap-2">
                  <TrendingUp className="h-5 w-5" />
                  Summarize project progress
                </CardTitle>
                <CardDescription>
                  Executive progress summary computed from live project task data.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {summarizeProgress.isError && (
                  <Alert variant="destructive">{extractApiError(summarizeProgress.error)}</Alert>
                )}
                <Button
                  type="button"
                  disabled={summarizeProgress.isPending}
                  onClick={() => summarizeProgress.mutate()}
                >
                  {summarizeProgress.isPending ? "Summarizing..." : "Generate progress summary"}
                </Button>

                {summarizeProgress.data && (
                  <div className="space-y-4 border-t border-border pt-4 text-sm">
                    <p className="font-medium">{summarizeProgress.data.output_data.summary}</p>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                      <div className="rounded-md border border-border p-3">
                        <p className="text-xs text-muted-foreground">Completion</p>
                        <p className="text-lg font-bold">
                          {summarizeProgress.data.output_data.metrics.completion_rate}%
                        </p>
                      </div>
                      <div className="rounded-md border border-border p-3">
                        <p className="text-xs text-muted-foreground">In Progress</p>
                        <p className="text-lg font-bold">
                          {summarizeProgress.data.output_data.metrics.in_progress_tasks}
                        </p>
                      </div>
                      <div className="rounded-md border border-border p-3">
                        <p className="text-xs text-muted-foreground">Blocked</p>
                        <p className="text-lg font-bold">
                          {summarizeProgress.data.output_data.metrics.blocked_tasks}
                        </p>
                      </div>
                      <div className="rounded-md border border-border p-3">
                        <p className="text-xs text-muted-foreground">Overdue</p>
                        <p className="text-lg font-bold">
                          {summarizeProgress.data.output_data.metrics.overdue_tasks}
                        </p>
                      </div>
                    </div>
                    <div>
                      <p className="font-medium mb-1">Recommendations</p>
                      <ul className="list-disc pl-5 space-y-1 text-muted-foreground">
                        {summarizeProgress.data.output_data.recommendations.map((rec, i) => (
                          <li key={i}>{rec}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          {activeTab === "deadline_risks" && (
            <Card>
              <CardHeader>
                <CardTitle className="inline-flex items-center gap-2">
                  <AlertTriangle className="h-5 w-5" />
                  Identify deadline risks
                </CardTitle>
                <CardDescription>
                  Detects overdue items, blockers, dependency conflicts, and overloaded assignees.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {deadlineRisks.isError && (
                  <Alert variant="destructive">{extractApiError(deadlineRisks.error)}</Alert>
                )}
                <Button
                  type="button"
                  disabled={deadlineRisks.isPending}
                  onClick={() => deadlineRisks.mutate()}
                >
                  {deadlineRisks.isPending ? "Scanning..." : "Scan for deadline risks"}
                </Button>

                {deadlineRisks.data && (
                  <div className="space-y-2 border-t border-border pt-4">
                    {deadlineRisks.data.output_data.risks.length === 0 ? (
                      <Alert variant="success">No deadline risks detected for this project.</Alert>
                    ) : (
                      deadlineRisks.data.output_data.risks.map((risk, idx) => (
                        <div
                          key={`${risk.title}-${idx}`}
                          className="rounded-md border border-border p-3 text-sm space-y-1"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-medium">{risk.title}</span>
                            <span
                              className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                                risk.severity === "high"
                                  ? "bg-red-500/15 text-red-600 dark:text-red-400"
                                  : "bg-amber-500/15 text-amber-700 dark:text-amber-300"
                              }`}
                            >
                              {risk.severity.toUpperCase()}
                            </span>
                          </div>
                          <p className="text-xs text-muted-foreground">{risk.detail}</p>
                          <p className="text-xs">
                            <strong>Mitigation:</strong> {risk.mitigation}
                          </p>
                        </div>
                      ))
                    )}
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          {activeTab === "weekly_report" && (
            <Card>
              <CardHeader>
                <CardTitle>Generate weekly project report</CardTitle>
                <CardDescription>
                  Compiles completed work, hours logged, upcoming deadlines, and active blockers.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {weeklyReport.isError && (
                  <Alert variant="destructive">{extractApiError(weeklyReport.error)}</Alert>
                )}
                <Button
                  type="button"
                  disabled={weeklyReport.isPending}
                  onClick={() => weeklyReport.mutate()}
                >
                  {weeklyReport.isPending ? "Compiling..." : "Generate weekly report"}
                </Button>

                {weeklyReport.data && (
                  <div className="space-y-2 border-t border-border pt-4">
                    <div className="flex justify-end">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => copyText(weeklyReport.data.output_data.markdown)}
                      >
                        <ClipboardCopy className="h-3.5 w-3.5 mr-1.5" />
                        {copied ? "Copied!" : "Copy report"}
                      </Button>
                    </div>
                    <pre className="whitespace-pre-wrap rounded-md border border-border bg-muted/30 p-4 text-xs font-mono">
                      {weeklyReport.data.output_data.markdown}
                    </pre>
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle>Recent AI runs</CardTitle>
              <CardDescription>Audited history for this project.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {(historyQuery.data?.results ?? []).length === 0 ? (
                <p className="text-sm text-muted-foreground">No AI runs recorded yet.</p>
              ) : (
                (historyQuery.data?.results ?? []).slice(0, 8).map((item) => (
                  <div
                    key={item.id}
                    className="flex flex-col sm:flex-row sm:items-center justify-between text-sm border-b border-border last:border-0 py-2"
                  >
                    <div>
                      <span className="font-medium">{AI_FEATURE_LABELS[item.feature]}</span>
                      <span className="text-xs text-muted-foreground ml-2">
                        by {item.user_name || item.user_email} · {item.provider} ({item.latency_ms}
                        ms)
                      </span>
                    </div>
                    <span className="text-xs text-muted-foreground">
                      {new Date(item.created_at).toLocaleString()}
                    </span>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
