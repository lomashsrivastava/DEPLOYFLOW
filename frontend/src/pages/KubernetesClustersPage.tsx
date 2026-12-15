import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface ClusterItem {
  id: string;
  name: string;
  provider: string;
  connection_status: string;
}

export function KubernetesClustersPage() {
  const { activeOrg } = useAuth();
  const [clusters, setClusters] = useState<ClusterItem[]>([]);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setClusters(await apiRequest<ClusterItem[]>(`/k8s/clusters?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Kubernetes Clusters</h1>
          <p className="text-sm text-slate-600">Encrypted cluster credentials, manifest validation, Helm releases, and multi-cluster rollouts.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/kubernetes/deployments" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">Deployments</Link>
          <Link to="/kubernetes/helm" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">Helm Releases</Link>
          <Link to="/kubernetes/workloads" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">Workloads</Link>
          <Link to="/kubernetes/config" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">Config</Link>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {clusters.length === 0 ? (
          <div className="rounded-xl border bg-white p-6 text-sm text-slate-500">No Kubernetes clusters registered.</div>
        ) : (
          clusters.map((c) => (
            <Link key={c.id} to={`/kubernetes/clusters/${c.id}`} className="rounded-xl border bg-white p-4 hover:border-blue-400">
              <p className="font-semibold text-slate-900">{c.name}</p>
              <p className="mt-1 text-xs text-slate-600">Provider: {c.provider} | Status: {c.connection_status}</p>
            </Link>
          ))
        )}
      </div>
    </div>
  );
}
