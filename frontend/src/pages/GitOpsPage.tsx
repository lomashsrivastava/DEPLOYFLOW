import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface GitOpsApp {
  id: string;
  name: string;
  desired_revision: string | null;
  observed_revision: string | null;
  sync_status: string;
  drift_status: string;
}

export function GitOpsPage() {
  const { activeOrg } = useAuth();
  const [apps, setApps] = useState<GitOpsApp[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setLoading(true);
    setError(null);
    try {
      setApps(await apiRequest<GitOpsApp[]>(`/gitops/applications?org_id=${activeOrg.id}`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load GitOps applications.");
    } finally {
      setLoading(false);
    }
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">GitOps Applications & Drift</h1>
        <p className="text-sm text-slate-600">Desired state from immutable Git revisions, drift detection, and policy-controlled reconciliation.</p>
      </div>
      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Application</th>
              <th className="px-4 py-3">Desired Revision</th>
              <th className="px-4 py-3">Sync Status</th>
              <th className="px-4 py-3">Drift Status</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {loading ? (
              <tr><td colSpan={4} className="px-4 py-8 text-center text-slate-500">Loading GitOps applications...</td></tr>
            ) : apps.length === 0 ? (
              <tr><td colSpan={4} className="px-4 py-8 text-center text-slate-500">No GitOps applications registered.</td></tr>
            ) : (
              apps.map((a) => (
                <tr key={a.id}>
                  <td className="px-4 py-3 font-medium">
                    <Link to={`/gitops/${a.id}`} className="text-blue-600 hover:underline">{a.name}</Link>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{a.desired_revision?.slice(0, 10) ?? "-"}</td>
                  <td className="px-4 py-3 text-xs">{a.sync_status}</td>
                  <td className="px-4 py-3 text-xs font-semibold">{a.drift_status}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
