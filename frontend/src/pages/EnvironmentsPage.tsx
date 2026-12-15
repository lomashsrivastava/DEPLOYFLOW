import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, Archive, CheckCircle2, Globe, Plus, ShieldAlert, ShieldCheck } from "lucide-react";
import { ApiError, apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { DeploymentEnvironment, DeploymentTarget, EnvType } from "../types";

export function EnvironmentsPage() {
  const { activeOrg } = useAuth();
  const [environments, setEnvironments] = useState<DeploymentEnvironment[]>([]);
  const [targets, setTargets] = useState<DeploymentTarget[]>([]);
  const [includeArchived, setIncludeArchived] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState("");
  const [envType, setEnvType] = useState<EnvType>("development");
  const [url, setUrl] = useState("");
  const [requiresApproval, setRequiresApproval] = useState(false);
  const [maxConcurrent, setMaxConcurrent] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const isAdmin = activeOrg?.role === "owner" || activeOrg?.role === "admin";

  const loadAll = useCallback(async () => {
    if (!activeOrg) { setLoading(false); return; }
    setLoading(true);
    setError(null);
    try {
      const [envList, targetList] = await Promise.all([
        apiRequest<DeploymentEnvironment[]>(`/environments?org_id=${activeOrg.id}&include_archived=${includeArchived}`),
        apiRequest<DeploymentTarget[]>(`/targets?org_id=${activeOrg.id}`),
      ]);
      setEnvironments(envList);
      setTargets(targetList);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load deployment environments.");
    } finally {
      setLoading(false);
    }
  }, [activeOrg, includeArchived]);

  useEffect(() => { void loadAll(); }, [loadAll]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeOrg) return;
    try {
      await apiRequest<DeploymentEnvironment>(`/environments?org_id=${activeOrg.id}`, {
        method: "POST",
        body: JSON.stringify({ name: name.trim(), env_type: envType, url: url.trim() || null, requires_approval: requiresApproval, max_concurrent_deployments: maxConcurrent }),
      });
      setName(""); setUrl(""); setShowCreate(false); setBanner("Environment created.");
      await loadAll();
    } catch (err) { setError(err instanceof ApiError ? err.message : "Failed to create environment."); }
  };

  const handleArchive = async (env: DeploymentEnvironment) => {
    if (!activeOrg) return;
    try {
      await apiRequest<DeploymentEnvironment>(`/environments/${env.id}/archive?org_id=${activeOrg.id}`, { method: "POST" });
      setBanner(`Archived environment "${env.name}".`);
      await loadAll();
    } catch (err) { setError(err instanceof ApiError ? err.message : "Failed to archive environment."); }
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Deployment Environments</h1>
          <p className="text-sm text-slate-600">Configure environments, approval policies, concurrency limits, and secrets.</p>
        </div>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <input type="checkbox" checked={includeArchived} onChange={(e) => setIncludeArchived(e.target.checked)} />
            Show archived
          </label>
          {isAdmin && (
            <button type="button" onClick={() => setShowCreate((v) => !v)} className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white">
              <Plus className="h-4 w-4" /> New Environment
            </button>
          )}
        </div>
      </div>
      {error && <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"><AlertCircle className="h-4 w-4" /><span>{error}</span></div>}
      {banner && <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700"><CheckCircle2 className="h-4 w-4" /><span>{banner}</span></div>}
      {showCreate && isAdmin && (
        <form onSubmit={handleCreate} className="space-y-4 rounded-xl border border-slate-200 bg-white p-5">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <input required minLength={2} maxLength={64} value={name} onChange={(e) => setName(e.target.value)} placeholder="Environment name" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            <select value={envType} onChange={(e) => { const n = e.target.value as EnvType; setEnvType(n); if (n === "production") setRequiresApproval(true); }} className="rounded-lg border border-slate-300 px-3 py-2 text-sm">
              <option value="development">development</option><option value="testing">testing</option><option value="staging">staging</option><option value="production">production</option><option value="custom">custom</option>
            </select>
            <input type="url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://app.example.com" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            <input type="number" min={1} max={5} value={maxConcurrent} onChange={(e) => setMaxConcurrent(Number(e.target.value))} className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={requiresApproval} onChange={(e) => setRequiresApproval(e.target.checked)} /> Require approval</label>
          <button type="submit" className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white">Create</button>
        </form>
      )}
      {loading ? <div className="rounded-xl border bg-white p-8 text-center text-sm text-slate-500">Loading environments...</div> : environments.length === 0 ? (
        <div className="rounded-xl border border-dashed bg-white p-10 text-center"><Globe className="mx-auto mb-3 h-8 w-8 text-slate-400" /><p className="font-medium">No deployment environments yet</p></div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {environments.map((env) => (
            <div key={env.id} className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
              <Link to={`/environments/${env.id}`} className="text-lg font-semibold text-slate-900 hover:text-indigo-600">{env.name}</Link>
              <div className="flex flex-wrap gap-2 text-xs">
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-medium">{env.env_type}</span>
                {env.requires_approval ? <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 font-medium text-amber-800"><ShieldCheck className="h-3 w-3" /> Approval Required</span> : <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 font-medium text-emerald-700"><ShieldAlert className="h-3 w-3" /> Auto-dispatch Allowed</span>}
              </div>
              <p className="text-xs text-slate-600">Targets: {targets.filter((t) => t.environment_id === env.id).length}</p>
              <div className="flex items-center justify-between border-t pt-3">
                <Link to={`/environments/${env.id}`} className="text-sm font-medium text-indigo-600">Configure & Secrets →</Link>
                {isAdmin && !env.is_archived && <button type="button" onClick={() => void handleArchive(env)} className="inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs"><Archive className="h-3.5 w-3.5" /> Archive</button>}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
