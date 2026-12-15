import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface HelmItem {
  id: string;
  release_name: string;
  chart_name: string;
  chart_version: string;
  namespace: string;
  status: string;
  revision: number;
}

export function HelmReleasesPage() {
  const { activeOrg } = useAuth();
  const [releases, setReleases] = useState<HelmItem[]>([]);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setReleases(await apiRequest<HelmItem[]>(`/k8s/helm/releases?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Helm Releases</h1>
      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Release</th>
              <th className="px-4 py-3">Chart</th>
              <th className="px-4 py-3">Namespace</th>
              <th className="px-4 py-3">Revision</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {releases.length === 0 ? (
              <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-500">No Helm releases installed.</td></tr>
            ) : (
              releases.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-3 font-medium">{r.release_name}</td>
                  <td className="px-4 py-3 text-xs">{r.chart_name}@{r.chart_version}</td>
                  <td className="px-4 py-3 text-xs">{r.namespace}</td>
                  <td className="px-4 py-3 text-xs">{r.revision}</td>
                  <td className="px-4 py-3 text-xs">{r.status}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
