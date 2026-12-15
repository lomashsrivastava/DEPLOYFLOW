import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface WorkloadItem {
  id: string;
  workload_kind: string;
  workload_name: string;
  namespace: string;
  replicas_desired: number;
  replicas_ready: number;
  canonical_image_ref: string;
  health_status: string;
}

export function KubernetesWorkloadsPage() {
  const { activeOrg } = useAuth();
  const [workloads, setWorkloads] = useState<WorkloadItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setLoading(true);
    setError(null);
    try {
      setWorkloads(await apiRequest<WorkloadItem[]>(`/k8s/deployments?org_id=${activeOrg.id}`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load workloads.");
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
        <h1 className="text-2xl font-bold text-slate-900">Kubernetes Workloads</h1>
        <p className="text-sm text-slate-600">Inspect validated workloads, ready replicas, and immutable image digests.</p>
      </div>
      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Workload</th>
              <th className="px-4 py-3">Namespace</th>
              <th className="px-4 py-3">Replicas</th>
              <th className="px-4 py-3">Health</th>
              <th className="px-4 py-3">Image</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {loading ? (
              <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-500">Loading workloads...</td></tr>
            ) : workloads.length === 0 ? (
              <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-500">No workloads deployed yet.</td></tr>
            ) : (
              workloads.map((w) => (
                <tr key={w.id}>
                  <td className="px-4 py-3 font-medium">{w.workload_kind}/{w.workload_name}</td>
                  <td className="px-4 py-3 text-xs">{w.namespace}</td>
                  <td className="px-4 py-3 text-xs">{w.replicas_ready}/{w.replicas_desired}</td>
                  <td className="px-4 py-3 text-xs">{w.health_status}</td>
                  <td className="px-4 py-3 font-mono text-xs">{w.canonical_image_ref.slice(0, 40)}...</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
