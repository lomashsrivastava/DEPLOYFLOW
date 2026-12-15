import { FormEvent, useCallback, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Plus, Rocket, RotateCcw, Terminal, XOctagon } from "lucide-react";
import { ApiError, apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { ContainerImage, Deployment, DeploymentEnvironment, DeploymentLogs, DeploymentTarget, RolloutStrategy } from "../types";

export function DeploymentsPage() {
  const { activeOrg } = useAuth();
  const [deployments, setDeployments] = useState<Deployment[]>([]);
  const [environments, setEnvironments] = useState<DeploymentEnvironment[]>([]);
  const [targets, setTargets] = useState<DeploymentTarget[]>([]);
  const [images, setImages] = useState<ContainerImage[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [envId, setEnvId] = useState("");
  const [imageId, setImageId] = useState("");
  const [selectedTargetIds, setSelectedTargetIds] = useState<string[]>([]);
  const [strategy, setStrategy] = useState<RolloutStrategy>("sequential");
  const [logsView, setLogsView] = useState<DeploymentLogs | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const canDeploy = activeOrg?.role === "owner" || activeOrg?.role === "admin" || activeOrg?.role === "developer";

  const loadAll = useCallback(async () => {
    if (!activeOrg) return;
    try {
      const [d, e, t, i] = await Promise.all([
        apiRequest<Deployment[]>(`/deployments?org_id=${activeOrg.id}`),
        apiRequest<DeploymentEnvironment[]>(`/environments?org_id=${activeOrg.id}`),
        apiRequest<DeploymentTarget[]>(`/targets?org_id=${activeOrg.id}`),
        apiRequest<ContainerImage[]>(`/images?org_id=${activeOrg.id}`),
      ]);
      setDeployments(d); setEnvironments(e); setTargets(t); setImages(i);
      if (e.length > 0) setEnvId((p) => p || e[0].id);
      const verified = i.filter((x) => x.digest_verified);
      if (verified.length > 0) setImageId((p) => p || verified[0].id);
    } catch (err) { setError(err instanceof ApiError ? err.message : "Failed to load deployments."); }
  }, [activeOrg]);

  useEffect(() => { void loadAll(); }, [loadAll]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeOrg || !envId || !imageId || selectedTargetIds.length === 0) return;
    const created = await apiRequest<Deployment>(`/deployments?org_id=${activeOrg.id}`, {
      method: "POST",
      body: JSON.stringify({ environment_id: envId, image_id: imageId, target_ids: selectedTargetIds, rollout_strategy: strategy }),
    });
    setShowCreate(false); setSelectedTargetIds([]);
    setBanner(`Deployment status: ${created.status}.`);
    await loadAll();
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div><h1 className="text-2xl font-bold text-slate-900">Multi-Target Deployments</h1></div>
        {canDeploy && <button type="button" onClick={() => setShowCreate((v) => !v)} className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white"><Plus className="h-4 w-4" /> New Deployment</button>}
      </div>
      {error && <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"><AlertCircle className="h-4 w-4" /><span>{error}</span></div>}
      {banner && <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700"><CheckCircle2 className="h-4 w-4" /><span>{banner}</span></div>}
      {showCreate && canDeploy && (
        <form onSubmit={handleCreate} className="space-y-3 rounded-xl border bg-white p-5">
          <select value={envId} onChange={(e) => setEnvId(e.target.value)} className="rounded border px-3 py-2 text-sm">{environments.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</select>
          <select value={imageId} onChange={(e) => setImageId(e.target.value)} className="ml-2 rounded border px-3 py-2 text-sm">{images.filter((i) => i.digest_verified).map((i) => <option key={i.id} value={i.id}>{i.image_name}:{i.tag}</option>)}</select>
          <select value={strategy} onChange={(e) => setStrategy(e.target.value as RolloutStrategy)} className="ml-2 rounded border px-3 py-2 text-sm"><option value="single">single</option><option value="sequential">sequential</option><option value="bounded_parallel">bounded_parallel</option></select>
          <div className="flex flex-wrap gap-2">
            {targets.filter((t) => t.environment_id === envId && t.is_enabled).map((t) => (
              <label key={t.id} className="flex items-center gap-1 text-xs border rounded px-2 py-1">
                <input type="checkbox" checked={selectedTargetIds.includes(t.id)} onChange={() => setSelectedTargetIds((p) => p.includes(t.id) ? p.filter((x) => x !== t.id) : [...p, t.id])} />
                {t.name}
              </label>
            ))}
          </div>
          <button type="submit" className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white">Trigger Deployment</button>
        </form>
      )}
      {deployments.length === 0 ? (
        <div className="rounded-xl border border-dashed bg-white p-10 text-center"><Rocket className="mx-auto mb-2 h-8 w-8 text-slate-400" /><p>No deployments yet</p></div>
      ) : (
        <div className="space-y-4">
          {deployments.map((dep) => (
            <div key={dep.id} className="space-y-3 rounded-xl border bg-white p-5">
              <div className="flex items-center justify-between">
                <div>
                  <span className="font-semibold">{environments.find((e) => e.id === dep.environment_id)?.name ?? dep.environment_id}</span>
                  <span className="ml-2 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium">{dep.status}</span>
                </div>
                <div className="flex gap-2">
                  <button type="button" onClick={() => void apiRequest<DeploymentLogs>(`/deployments/${dep.id}/logs?org_id=${activeOrg.id}`).then(setLogsView)} className="inline-flex items-center gap-1 rounded border px-2.5 py-1 text-xs"><Terminal className="h-3.5 w-3.5" /> Logs</button>
                  {canDeploy && (dep.status === "pending_approval" || dep.status === "queued") && <button type="button" onClick={() => void apiRequest(`/deployments/${dep.id}/cancel?org_id=${activeOrg.id}`, { method: "POST" }).then(loadAll)} className="inline-flex items-center gap-1 rounded border border-red-200 px-2.5 py-1 text-xs text-red-600"><XOctagon className="h-3.5 w-3.5" /> Cancel</button>}
                  {canDeploy && (dep.status === "failed" || dep.status === "partially_succeeded") && <button type="button" onClick={() => void apiRequest(`/deployments/${dep.id}/retry?org_id=${activeOrg.id}`, { method: "POST" }).then(loadAll)} className="inline-flex items-center gap-1 rounded border border-indigo-200 px-2.5 py-1 text-xs text-indigo-600"><RotateCcw className="h-3.5 w-3.5" /> Retry</button>}
                </div>
              </div>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                {dep.target_executions.map((te) => (
                  <div key={te.id} className="flex justify-between rounded bg-slate-50 px-3 py-2 text-xs">
                    <span>{te.target_name}</span><span>{te.status}</span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
      {logsView && <pre className="rounded-xl bg-slate-900 p-4 text-xs text-slate-100 overflow-auto">{logsView.logs}</pre>}
    </div>
  );
}
