import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface K8sDepItem {
  id: string;
  workload_name: string;
  namespace: string;
  status: string;
  health_status: string;
}

export function KubernetesDeploymentsPage() {
  const { activeOrg } = useAuth();
  const [deps, setDeps] = useState<K8sDepItem[]>([]);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setDeps(await apiRequest<K8sDepItem[]>(`/k8s/deployments?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Kubernetes Multi-Cluster Deployments</h1>
      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Workload</th>
              <th className="px-4 py-3">Namespace</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Health</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {deps.length === 0 ? (
              <tr><td colSpan={4} className="px-4 py-8 text-center text-slate-500">No Kubernetes deployments recorded.</td></tr>
            ) : (
              deps.map((d) => (
                <tr key={d.id}>
                  <td className="px-4 py-3 font-medium">{d.workload_name}</td>
                  <td className="px-4 py-3 text-xs">{d.namespace}</td>
                  <td className="px-4 py-3 text-xs">{d.status}</td>
                  <td className="px-4 py-3 text-xs">{d.health_status}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

