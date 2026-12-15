import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  Code2,
  Play,
  Plus,
  RefreshCw,
  RotateCcw,
  Square,
  Trash2,
  UploadCloud,
  Workflow,
} from "lucide-react";
import { API_BASE, ApiError, apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type {
  Pipeline,
  PipelineConfig,
  PipelineExecution,
  PipelineJob,
  PipelineStageConfig,
  PipelineSummary,
  Repository,
  RepositoryListResponse,
} from "../types";

const ALLOWED_RUNNERS = ["ubuntu-latest", "ubuntu-22.04", "ubuntu-24.04"];

export function PipelinesPage() {
  const { activeOrg } = useAuth();
  const [pipelines, setPipelines] = useState<Pipeline[]>([]);
  const [repos, setRepos] = useState<Repository[]>([]);
  const [summary, setSummary] = useState<PipelineSummary | null>(null);
  const [selectedPipeline, setSelectedPipeline] = useState<Pipeline | null>(null);
  const [runs, setRuns] = useState<PipelineExecution[]>([]);
  const [selectedRun, setSelectedRun] = useState<PipelineExecution | null>(null);
  const [jobs, setJobs] = useState<PipelineJob[]>([]);
  const [jobLogs, setJobLogs] = useState<string | null>(null);

  const [showBuilder, setShowBuilder] = useState(false);
  const [name, setName] = useState("");
  const [repoId, setRepoId] = useState("");
  const [branch, setBranch] = useState("main");
  const [pipelineType, setPipelineType] = useState<"ci" | "cd_ready" | "ci_cd_ready" | "custom">("ci");
  const [retryAttempts, setRetryAttempts] = useState(0);
  const [stages, setStages] = useState<PipelineStageConfig[]>([
    {
      name: "lint",
      needs: [],
      jobs: [
        {
          name: "code-lint",
          runner: "ubuntu-latest",
          timeout_minutes: 10,
          env: {},
          secret_refs: [],
          steps: [{ uses: "actions/checkout@v4" }, { run: "echo 'Lint check'" }],
        },
      ],
    },
  ]);

  const [yamlPreview, setYamlPreview] = useState<string | null>(null);
  const [validationResult, setValidationResult] = useState<{ valid: boolean; errors: string[] } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const isAdmin = activeOrg?.role === "owner" || activeOrg?.role === "admin";
  const canExecute = isAdmin || activeOrg?.role === "developer";

  const loadAll = useCallback(async () => {
    if (!activeOrg) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [pList, rList, sum] = await Promise.all([
        apiRequest<Pipeline[]>(`/pipelines?org_id=${activeOrg.id}`),
        apiRequest<RepositoryListResponse>(`/repositories?org_id=${activeOrg.id}&per_page=100`),
        apiRequest<PipelineSummary>(`/dashboard/pipeline-summary?org_id=${activeOrg.id}`),
      ]);
      setPipelines(pList);
      setRepos(rList.items);
      setSummary(sum);
      if (rList.items.length > 0) {
        setRepoId((prev) => prev || rList.items[0].id);
        setBranch((prev) => prev || rList.items[0].default_branch);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load pipelines.");
    } finally {
      setLoading(false);
    }
  }, [activeOrg]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const buildConfigPayload = (): PipelineConfig => ({
    version: "1",
    name: name.trim() || "Untitled Pipeline",
    pipeline_type: pipelineType,
    repository: { id: repoId || "repo", branch: branch.trim() || "main" },
    triggers: {
      push: { branches: [branch.trim() || "main"] },
      pull_request: { branches: [branch.trim() || "main"] },
      manual: true,
    },
    retry_attempts: retryAttempts,
    stages,
  });

  const handleValidateBuilder = async () => {
    if (!activeOrg) return;
    setError(null);
    try {
      const res = await apiRequest<{ valid: boolean; errors: string[]; generated_workflow_yaml?: string }>(
        `/pipelines/validate?org_id=${activeOrg.id}`,
        { method: "POST", body: JSON.stringify({ config: buildConfigPayload() }) }
      );
      setValidationResult({ valid: res.valid, errors: res.errors });
      if (res.generated_workflow_yaml) {
        setYamlPreview(res.generated_workflow_yaml);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Validation request failed.");
    }
  };

  const handleCreatePipeline = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeOrg) return;
    setError(null);
    try {
      const created = await apiRequest<Pipeline>(`/pipelines?org_id=${activeOrg.id}`, {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          repository_id: repoId,
          pipeline_type: pipelineType,
          branch: branch.trim(),
          config: buildConfigPayload(),
        }),
      });
      setShowBuilder(false);
      setName("");
      setBanner(`Pipeline "${created.name}" saved (workflow not yet published).`);
      await loadAll();
      await selectPipeline(created);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create pipeline.");
    }
  };

  const selectPipeline = async (p: Pipeline) => {
    if (!activeOrg) return;
    setSelectedPipeline(p);
    setSelectedRun(null);
    setJobs([]);
    setJobLogs(null);
    try {
      const [runList, yamlRes] = await Promise.all([
        apiRequest<PipelineExecution[]>(`/pipelines/${p.id}/runs?org_id=${activeOrg.id}`),
        fetch(`${API_BASE}/pipelines/${p.id}/yaml-preview?org_id=${activeOrg.id}`, {
          headers: { Authorization: `Bearer ${localStorage.getItem("deployflow_access_token") ?? ""}` },
        }).then((r) => (r.ok ? r.text() : "")),
      ]);
      setRuns(runList);
      setYamlPreview(yamlRes || null);
    } catch {
      setRuns([]);
    }
  };

  const handlePublishWorkflow = async (pipelineId: string) => {
    if (!activeOrg) return;
    setError(null);
    try {
      const updated = await apiRequest<Pipeline>(
        `/pipelines/${pipelineId}/publish-workflow?org_id=${activeOrg.id}`,
        { method: "POST" }
      );
      setSelectedPipeline(updated);
      setBanner(`Workflow published to ${updated.workflow_path}.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to publish workflow.");
    }
  };

  const handleDispatchRun = async (pipelineId: string) => {
    if (!activeOrg) return;
    setError(null);
    try {
      const run = await apiRequest<PipelineExecution>(
        `/pipelines/${pipelineId}/runs?org_id=${activeOrg.id}`,
        { method: "POST", body: JSON.stringify({}) }
      );
      setBanner(`Run dispatch requested (status: ${run.status}).`);
      if (selectedPipeline) await selectPipeline(selectedPipeline);
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to dispatch workflow run.");
    }
  };

  const inspectRun = async (run: PipelineExecution, sync = false) => {
    if (!activeOrg) return;
    setJobLogs(null);
    try {
      const [rData, jData] = await Promise.all([
        apiRequest<PipelineExecution>(`/pipeline-runs/${run.id}?org_id=${activeOrg.id}&sync=${sync}`),
        apiRequest<PipelineJob[]>(`/pipeline-runs/${run.id}/jobs?org_id=${activeOrg.id}`),
      ]);
      setSelectedRun(rData);
      setJobs(jData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to inspect run.");
    }
  };

  const handleCancelRun = async (runId: string) => {
    if (!activeOrg) return;
    try {
      const r = await apiRequest<PipelineExecution>(
        `/pipeline-runs/${runId}/cancel?org_id=${activeOrg.id}`,
        { method: "POST" }
      );
      setSelectedRun(r);
      if (selectedPipeline) await selectPipeline(selectedPipeline);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to cancel run.");
    }
  };

  const handleRerun = async (runId: string) => {
    if (!activeOrg) return;
    try {
      const r = await apiRequest<PipelineExecution>(
        `/pipeline-runs/${runId}/rerun?org_id=${activeOrg.id}`,
        { method: "POST" }
      );
      setSelectedRun(r);
      if (selectedPipeline) await selectPipeline(selectedPipeline);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to rerun workflow.");
    }
  };

  const handleViewLogs = async (jobId: string) => {
    if (!activeOrg) return;
    try {
      const res = await apiRequest<{ logs: string }>(`/pipeline-jobs/${jobId}/logs?org_id=${activeOrg.id}`);
      setJobLogs(res.logs);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to fetch job logs.");
    }
  };

  const addStage = () => {
    const idx = stages.length + 1;
    setStages([
      ...stages,
      {
        name: `stage-${idx}`,
        needs: stages.length > 0 ? [stages[stages.length - 1].name] : [],
        jobs: [
          {
            name: `job-${idx}`,
            runner: "ubuntu-latest",
            timeout_minutes: 15,
            env: {},
            secret_refs: [],
            steps: [{ uses: "actions/checkout@v4" }, { run: "echo 'Running stage'" }],
          },
        ],
      },
    ]);
  };

  const moveStage = (index: number, dir: -1 | 1) => {
    const next = [...stages];
    const target = index + dir;
    if (target < 0 || target >= next.length) return;
    [next[index], next[target]] = [next[target], next[index]];
    setStages(next);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">CI/CD Pipelines</h2>
          <p className="text-sm text-slate-500">Build workflows, publish to GitHub Actions, and monitor executions</p>
        </div>
        {canExecute && (
          <button
            type="button"
            onClick={() => setShowBuilder((v) => !v)}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium"
          >
            <Plus className="w-4 h-4" />
            <span>{showBuilder ? "Close Builder" : "New Pipeline"}</span>
          </button>
        )}
      </div>

      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          <div className="bg-white rounded-xl border border-slate-200 p-4">
            <div className="text-xs text-slate-500">Total Pipelines</div>
            <div className="text-xl font-bold text-slate-900">{summary.total_pipelines}</div>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-4">
            <div className="text-xs text-slate-500">Published Workflows</div>
            <div className="text-xl font-bold text-slate-900">{summary.published_workflows}</div>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-4">
            <div className="text-xs text-slate-500">Active Runs</div>
            <div className="text-xl font-bold text-blue-600">{summary.active_runs}</div>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-4">
            <div className="text-xs text-slate-500">Successful Runs</div>
            <div className="text-xl font-bold text-emerald-600">{summary.successful_runs}</div>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-4">
            <div className="text-xs text-slate-500">Failed Runs</div>
            <div className="text-xl font-bold text-red-600">{summary.failed_runs}</div>
          </div>
        </div>
      )}

      {banner && (
        <div role="status" className="p-3.5 rounded-lg bg-emerald-50 border border-emerald-200 text-sm text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{banner}</span>
        </div>
      )}

      {error && (
        <div role="alert" className="p-3.5 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {showBuilder && (
        <form onSubmit={handleCreatePipeline} className="bg-white rounded-xl border border-slate-200 p-6 space-y-5 shadow-sm">
          <h3 className="text-base font-semibold text-slate-900">Visual Pipeline Builder</h3>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div>
              <label htmlFor="pl-name" className="block text-xs font-medium text-slate-700 mb-1">Pipeline Name</label>
              <input
                id="pl-name"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Backend CI"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label htmlFor="pl-repo" className="block text-xs font-medium text-slate-700 mb-1">Repository</label>
              <select
                id="pl-repo"
                required
                value={repoId}
                onChange={(e) => setRepoId(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
              >
                {repos.length === 0 && <option value="">No synced repositories</option>}
                {repos.map((r) => (
                  <option key={r.id} value={r.id}>{r.full_name}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="pl-branch" className="block text-xs font-medium text-slate-700 mb-1">Branch</label>
              <input
                id="pl-branch"
                required
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label htmlFor="pl-type" className="block text-xs font-medium text-slate-700 mb-1">Type</label>
              <select
                id="pl-type"
                value={pipelineType}
                onChange={(e) => setPipelineType(e.target.value as "ci" | "cd_ready" | "ci_cd_ready" | "custom")}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
              >
                <option value="ci">CI</option>
                <option value="cd_ready">CD-Ready</option>
                <option value="ci_cd_ready">CI + CD-Ready</option>
                <option value="custom">Custom</option>
              </select>
            </div>
          </div>

          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Stages & Jobs</span>
              <div className="flex items-center gap-3">
                <label className="text-xs text-slate-600 flex items-center gap-1">
                  Retries:
                  <input
                    type="number"
                    min={0}
                    max={3}
                    value={retryAttempts}
                    onChange={(e) => setRetryAttempts(Number(e.target.value))}
                    className="w-14 px-2 py-1 border border-slate-300 rounded text-xs"
                  />
                </label>
                <button
                  type="button"
                  onClick={addStage}
                  className="px-3 py-1 rounded-md border border-slate-300 text-xs font-medium hover:bg-slate-50"
                >
                  + Add Stage
                </button>
              </div>
            </div>

            {stages.map((st, idx) => (
              <div key={idx} className="border border-slate-200 rounded-lg p-4 bg-slate-50 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <input
                      value={st.name}
                      onChange={(e) => {
                        const next = [...stages];
                        next[idx] = { ...st, name: e.target.value };
                        setStages(next);
                      }}
                      className="px-2.5 py-1 rounded border border-slate-300 text-sm font-medium bg-white"
                      aria-label={`Stage ${idx + 1} name`}
                    />
                    <select
                      value={st.jobs[0]?.runner ?? "ubuntu-latest"}
                      onChange={(e) => {
                        const next = [...stages];
                        next[idx].jobs[0].runner = e.target.value;
                        setStages(next);
                      }}
                      className="px-2 py-1 rounded border border-slate-300 text-xs bg-white"
                    >
                      {ALLOWED_RUNNERS.map((r) => (
                        <option key={r} value={r}>{r}</option>
                      ))}
                    </select>
                  </div>
                  <div className="flex items-center gap-1">
                    <button type="button" onClick={() => moveStage(idx, -1)} className="p-1 text-slate-500 hover:text-slate-800" aria-label="Move stage up">
                      <ArrowUp className="w-4 h-4" />
                    </button>
                    <button type="button" onClick={() => moveStage(idx, 1)} className="p-1 text-slate-500 hover:text-slate-800" aria-label="Move stage down">
                      <ArrowDown className="w-4 h-4" />
                    </button>
                    {stages.length > 1 && (
                      <button
                        type="button"
                        onClick={() => setStages(stages.filter((_, i) => i !== idx))}
                        className="p-1 text-red-500 hover:text-red-700"
                        aria-label="Remove stage"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </div>
                <input
                  value={st.jobs[0]?.steps.find((s) => s.run)?.run ?? ""}
                  onChange={(e) => {
                    const next = [...stages];
                    next[idx].jobs[0].steps = [{ uses: "actions/checkout@v4" }, { run: e.target.value }];
                    setStages(next);
                  }}
                  placeholder="Command (e.g., pytest backend/tests)"
                  className="w-full px-3 py-1.5 rounded border border-slate-300 text-xs font-mono bg-white"
                />
              </div>
            ))}
          </div>

          {validationResult && (
            <div className={`p-3 rounded-lg text-xs ${validationResult.valid ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-700"}`}>
              {validationResult.valid ? "Configuration is valid." : validationResult.errors.join(" ")}
            </div>
          )}

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={handleValidateBuilder}
              className="px-4 py-2 rounded-lg border border-slate-300 text-sm font-medium hover:bg-slate-50"
            >
              Validate & Preview YAML
            </button>
            <button
              type="submit"
              disabled={!repoId}
              className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium disabled:opacity-50"
            >
              Save Pipeline
            </button>
          </div>
        </form>
      )}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        {loading ? (
          <div className="p-6 text-sm text-slate-500">Loading pipelines...</div>
        ) : pipelines.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-500">
            <Workflow className="w-8 h-8 mx-auto text-slate-400 mb-2" />
            No pipelines configured yet. Click &ldquo;New Pipeline&rdquo; to build one.
          </div>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Name</th>
                <th className="px-5 py-3">Branch</th>
                <th className="px-5 py-3">Workflow Status</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {pipelines.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50">
                  <td className="px-5 py-3.5 font-medium text-slate-900">
                    <button type="button" onClick={() => selectPipeline(p)} className="hover:text-blue-600">
                      {p.name}
                    </button>
                  </td>
                  <td className="px-5 py-3.5 font-mono text-xs text-slate-600">{p.branch}</td>
                  <td className="px-5 py-3.5 text-xs">
                    <span
                      className={`px-2 py-0.5 rounded capitalize ${
                        p.workflow_status === "published"
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {p.workflow_status === "draft" ? "Workflow not yet published" : p.workflow_status}
                    </span>
                  </td>
                  <td className="px-5 py-3.5 text-right space-x-2">
                    {isAdmin && (
                      <button
                        type="button"
                        onClick={() => handlePublishWorkflow(p.id)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-300 text-xs font-medium hover:bg-slate-100"
                      >
                        <UploadCloud className="w-3.5 h-3.5" />
                        <span>Publish</span>
                      </button>
                    )}
                    {canExecute && (
                      <button
                        type="button"
                        onClick={() => handleDispatchRun(p.id)}
                        disabled={p.workflow_status === "draft"}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-blue-600 text-white text-xs font-medium disabled:opacity-40"
                      >
                        <Play className="w-3.5 h-3.5" />
                        <span>Run</span>
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {(yamlPreview || selectedPipeline) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {yamlPreview && (
            <div className="bg-slate-900 text-slate-100 rounded-xl p-5 overflow-x-auto">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
                <Code2 className="w-4 h-4" />
                <span>Generated GitHub Actions YAML</span>
              </div>
              <pre className="text-xs font-mono whitespace-pre-wrap">{yamlPreview}</pre>
            </div>
          )}

          {selectedPipeline && (
            <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
              <h3 className="text-sm font-semibold text-slate-900">
                Execution History — {selectedPipeline.name}
              </h3>
              {runs.length === 0 ? (
                <p className="text-xs text-slate-500">No executions recorded yet.</p>
              ) : (
                <ul className="divide-y divide-slate-100 text-xs">
                  {runs.map((r) => (
                    <li key={r.id} className="py-2.5 flex items-center justify-between">
                      <div>
                        <span className="font-mono font-medium mr-2">{r.status}</span>
                        <span className="text-slate-500">{r.branch}</span>
                      </div>
                      <button
                        type="button"
                        onClick={() => inspectRun(r, false)}
                        className="text-blue-600 hover:underline font-medium"
                      >
                        Inspect Run
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      )}

      {selectedRun && (
        <div className="bg-white rounded-xl border border-slate-200 p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Run {selectedRun.id.slice(0, 8)} — <span className="capitalize">{selectedRun.status}</span>
              </h3>
              <p className="text-xs text-slate-500">
                Branch: {selectedRun.branch} · Attempt #{selectedRun.github_run_attempt}
              </p>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => inspectRun(selectedRun, true)}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded border border-slate-300 text-xs font-medium"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Sync Status</span>
              </button>
              {canExecute && !["success", "failure", "failed", "cancelled"].includes(selectedRun.status) && (
                <button
                  type="button"
                  onClick={() => handleCancelRun(selectedRun.id)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded border border-red-200 text-red-600 text-xs font-medium"
                >
                  <Square className="w-3.5 h-3.5" />
                  <span>Cancel</span>
                </button>
              )}
              {canExecute && (
                <button
                  type="button"
                  onClick={() => handleRerun(selectedRun.id)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-slate-900 text-white text-xs font-medium"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  <span>Rerun</span>
                </button>
              )}
            </div>
          </div>

          {jobs.length > 0 && (
            <div className="space-y-2">
              <h4 className="text-xs font-semibold uppercase text-slate-500">Jobs</h4>
              {jobs.map((j) => (
                <div key={j.id} className="flex items-center justify-between p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs">
                  <div>
                    <span className="font-medium text-slate-900 mr-2">{j.job_name ?? j.stage_name}</span>
                    <span className="px-2 py-0.5 rounded bg-slate-200 text-slate-800">{j.status}</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleViewLogs(j.id)}
                    className="text-blue-600 hover:underline font-medium"
                  >
                    View Logs
                  </button>
                </div>
              ))}
            </div>
          )}

          {jobLogs !== null && (
            <div className="bg-slate-950 text-emerald-300 rounded-lg p-4 text-xs font-mono whitespace-pre-wrap max-h-64 overflow-y-auto">
              {jobLogs || "No log output available."}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
