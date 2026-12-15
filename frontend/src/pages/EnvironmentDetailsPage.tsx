import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, KeyRound, Trash2 } from "lucide-react";
import { ApiError, apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { DeploymentEnvironment, DeploymentTarget, EnvironmentSecretMeta } from "../types";

export function EnvironmentDetailsPage() {
  const { envId } = useParams<{ envId: string }>();
  const { activeOrg } = useAuth();
  const [env, setEnv] = useState<DeploymentEnvironment | null>(null);
  const [secrets, setSecrets] = useState<EnvironmentSecretMeta[]>([]);
  const [targets, setTargets] = useState<DeploymentTarget[]>([]);
  const [secretKey, setSecretKey] = useState("");
  const [secretValue, setSecretValue] = useState("");
  const [error, setError] = useState<string | null>(null);

  const isAdmin = activeOrg?.role === "owner" || activeOrg?.role === "admin";
  const canManageSecrets = isAdmin || activeOrg?.role === "developer";

  const loadDetails = useCallback(async () => {
    if (!activeOrg || !envId) return;
    try {
      const [e, s, t] = await Promise.all([
        apiRequest<DeploymentEnvironment>(`/environments/${envId}?org_id=${activeOrg.id}`),
        apiRequest<EnvironmentSecretMeta[]>(`/environments/${envId}/secrets?org_id=${activeOrg.id}`),
        apiRequest<DeploymentTarget[]>(`/targets?org_id=${activeOrg.id}&environment_id=${envId}`),
      ]);
      setEnv(e); setSecrets(s); setTargets(t);
    } catch (err) { setError(err instanceof ApiError ? err.message : "Failed to load environment."); }
  }, [activeOrg, envId]);

  useEffect(() => { void loadDetails(); }, [loadDetails]);

  const handleUpsertSecret = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeOrg || !envId) return;
    await apiRequest<EnvironmentSecretMeta>(`/environments/${envId}/secrets?org_id=${activeOrg.id}`, {
      method: "PUT",
      body: JSON.stringify({ key_name: secretKey.trim().toUpperCase(), secret_value: secretValue }),
    });
    setSecretKey(""); setSecretValue("");
    await loadDetails();
  };

  if (!env) return <div className="p-6 text-sm text-slate-600">{error ?? "Loading..."}</div>;

  return (
    <div className="space-y-6">
      <Link to="/environments" className="inline-flex items-center gap-1 text-xs text-indigo-600"><ArrowLeft className="h-3.5 w-3.5" /> Back to Environments</Link>
      <h1 className="text-2xl font-bold text-slate-900">{env.name}</h1>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border bg-white p-5 space-y-2">
          <h2 className="font-semibold">Targets ({targets.length})</h2>
          {targets.map((t) => <div key={t.id} className="text-sm">{t.name} ({t.target_type})</div>)}
        </div>
        <div className="rounded-xl border bg-white p-5 space-y-3">
          <div className="flex items-center gap-2"><KeyRound className="h-4 w-4 text-indigo-600" /><h2 className="font-semibold">Encrypted Secrets</h2></div>
          {secrets.map((s) => (
            <div key={s.id} className="flex justify-between text-xs bg-slate-50 p-2 rounded">
              <span>{s.key_name} {s.masked_preview}</span>
              {isAdmin && <button type="button" onClick={() => void apiRequest(`/environments/${envId}/secrets/${s.id}?org_id=${activeOrg?.id}`, { method: "DELETE" }).then(loadDetails)}><Trash2 className="h-3.5 w-3.5 text-red-600" /></button>}
            </div>
          ))}
          {canManageSecrets && (
            <form onSubmit={handleUpsertSecret} className="space-y-2 pt-2">
              <input required placeholder="SECRET_KEY" value={secretKey} onChange={(e) => setSecretKey(e.target.value)} className="w-full rounded border px-3 py-1.5 text-xs" />
              <input required type="password" placeholder="Secret value" value={secretValue} onChange={(e) => setSecretValue(e.target.value)} className="w-full rounded border px-3 py-1.5 text-xs" />
              <button type="submit" className="rounded bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white">Save Secret</button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
