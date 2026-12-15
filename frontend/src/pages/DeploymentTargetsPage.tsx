import { FormEvent, useCallback, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Plus, RefreshCw, Server, Trash2 } from "lucide-react";
import { ApiError, apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { DeploymentEnvironment, DeploymentTarget, TargetType } from "../types";

export function DeploymentTargetsPage() {
  const { activeOrg } = useAuth();
  const [targets, setTargets] = useState<DeploymentTarget[]>([]);
  const [environments, setEnvironments] = useState<DeploymentEnvironment[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [envId, setEnvId] = useState("");
  const [name, setName] = useState("");
  const [targetType, setTargetType] = useState<TargetType>("mock_sandbox");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const isAdmin = activeOrg?.role === "owner" || activeOrg?.role === "admin";

  const loadAll = useCallback(async () => {
    if (!activeOrg) { setLoading(false); return; }
    setLoading(true);
    try {
      const [t, e] = await Promise.all([
        apiRequest<DeploymentTarget[]>(`/targets?org_id=${activeOrg.id}`),
        apiRequest<DeploymentEnvironment[]>(`/environments?org_id=${activeOrg.id}`),
      ]);
      setTargets(t); setEnvironments(e);
      if (e.length > 0) setEnvId((p) => p || e[0].id);
    } catch (err) { setError(err instanceof ApiError ? err.message : "Failed to load targets."); }
    finally { setLoading(false); }
  }, [activeOrg]);

  useEffect(() => { void loadAll(); }, [loadAll]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeOrg || !envId) return;
    await apiRequest<DeploymentTarget>(`/targets?org_id=${activeOrg.id}`, {
      method: "POST",
      body: JSON.stringify({ environment_id: envId, name: name.trim(), target_type: targetType, is_enabled: true }),
    });
    setName(""); setShowCreate(false); setBanner("Target registered.");
    await loadAll();
  };

  const handleValidate = async (t: DeploymentTarget) => {
    if (!activeOrg) return;
    const res = await apiRequest<DeploymentTarget>(`/targets/${t.id}/validate?org_id=${activeOrg.id}`, { method: "POST" });
    setBanner(`Target "${res.name}" validation: ${res.connection_status}.`);
    await loadAll();
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div><h1 className="text-2xl font-bold text-slate-900">Deployment Targets</h1></div>
        {isAdmin && <button type="button" onClick={() => setShowCreate((v) => !v)} className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white"><Plus className="h-4 w-4" /> Register Target</button>}
      </div>
      {error && <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"><AlertCircle className="h-4 w-4" /><span>{error}</span></div>}
      {banner && <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700"><CheckCircle2 className="h-4 w-4" /><span>{banner}</span></div>}
      {showCreate && isAdmin && (
        <form onSubmit={handleCreate} className="space-y-3 rounded-xl border bg-white p-5">
          <select value={envId} onChange={(e) => setEnvId(e.target.value)} className="rounded border px-3 py-2 text-sm">{environments.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</select>
          <input required placeholder="Target name" value={name} onChange={(e) => setName(e.target.value)} className="ml-2 rounded border px-3 py-2 text-sm" />
          <select value={targetType} onChange={(e) => setTargetType(e.target.value as TargetType)} className="ml-2 rounded border px-3 py-2 text-sm">
            <option value="mock_sandbox">mock_sandbox</option><option value="kubernetes_adapter">kubernetes_adapter</option>
          </select>
          <button type="submit" className="ml-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white">Register</button>
        </form>
      )}
      {loading ? <div className="p-6 text-sm text-slate-500">Loading targets...</div> : targets.length === 0 ? (
        <div className="rounded-xl border border-dashed bg-white p-10 text-center"><Server className="mx-auto mb-2 h-8 w-8 text-slate-400" /><p>No targets registered</p></div>
      ) : (
        <div className="overflow-hidden rounded-xl border bg-white">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase"><tr><th className="px-4 py-3">Target</th><th className="px-4 py-3">Adapter</th><th className="px-4 py-3">Status</th><th className="px-4 py-3 text-right">Actions</th></tr></thead>
            <tbody className="divide-y">
              {targets.map((t) => (
                <tr key={t.id}>
                  <td className="px-4 py-3 font-medium">{t.name}</td>
                  <td className="px-4 py-3 font-mono text-xs">{t.target_type}</td>
                  <td className="px-4 py-3 text-xs">{t.is_enabled ? t.connection_status : "disabled"}</td>
                  <td className="px-4 py-3 text-right space-x-2">
                    {isAdmin && (
                      <>
                        <button type="button" onClick={() => void handleValidate(t)} className="inline-flex items-center gap-1 rounded border px-2.5 py-1 text-xs"><RefreshCw className="h-3 w-3" /> Validate</button>
                        <button type="button" onClick={() => void apiRequest(`/targets/${t.id}?org_id=${activeOrg.id}`, { method: "DELETE" }).then(loadAll)} className="inline-flex items-center rounded border px-2 py-1 text-xs text-red-600"><Trash2 className="h-3.5 w-3.5" /></button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
