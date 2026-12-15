import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface ClusterDetail {
  id: string;
  name: string;
  provider: string;
  api_server_url: string;
  auth_mode: string;
  is_enabled: boolean;
  connection_status: string;
  allowed_namespaces_json: string[] | null;
}

export function ClusterDetailsPage() {
  const { clusterId } = useParams<{ clusterId: string }>();
  const { activeOrg } = useAuth();
  const [cluster, setCluster] = useState<ClusterDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeOrg || !clusterId) return;
    setLoading(true);
    setError(null);
    try {
      const list = await apiRequest<ClusterDetail[]>(`/k8s/clusters?org_id=${activeOrg.id}`);
      setCluster(list.find((c) => c.id === clusterId) ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load cluster.");
    } finally {
      setLoading(false);
    }
  }, [activeOrg, clusterId]);

  useEffect(() => {
    void load();
  }, [load]);

  const validateCluster = async () => {
    if (!activeOrg || !clusterId) return;
    setError(null);
    try {
      const updated = await apiRequest<ClusterDetail>(`/k8s/clusters/${clusterId}/validate?org_id=${activeOrg.id}`, {
        method: "POST",
      });
      setCluster(updated);
      setMessage(`Connection status: ${updated.connection_status}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Validation failed.");
    }
  };

  const revokeCluster = async () => {
    if (!activeOrg || !clusterId) return;
    if (!window.confirm("Revoke credentials for this cluster?")) return;
    setError(null);
    try {
      const updated = await apiRequest<ClusterDetail>(`/k8s/clusters/${clusterId}/revoke?org_id=${activeOrg.id}`, {
        method: "POST",
      });
      setCluster(updated);
      setMessage("Cluster credentials revoked.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Revocation failed.");
    }
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">Cluster Details</h1>
      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      {message && <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700">{message}</div>}
      {loading ? (
        <p className="text-sm text-slate-500">Loading cluster...</p>
      ) : cluster ? (
        <div className="rounded-xl border bg-white p-4 space-y-3 text-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="font-semibold text-slate-900">{cluster.name} ({cluster.provider})</p>
              <p className="text-xs text-slate-600 font-mono">{cluster.api_server_url}</p>
            </div>
            <div className="flex gap-2">
              <button type="button" onClick={() => void validateCluster()} className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white">
                Validate Connection
              </button>
              <button type="button" onClick={() => void revokeCluster()} className="rounded-lg border border-red-300 px-3 py-1.5 text-xs font-medium text-red-700">
                Revoke Credentials
              </button>
            </div>
          </div>
          <p className="text-xs text-slate-600">
            Auth: {cluster.auth_mode} | Status: {cluster.connection_status} | Namespaces:{" "}
            {(cluster.allowed_namespaces_json ?? ["default"]).join(", ")}
          </p>
        </div>
      ) : (
        <p className="text-sm text-slate-500">Cluster not found.</p>
      )}
    </div>
  );
}
