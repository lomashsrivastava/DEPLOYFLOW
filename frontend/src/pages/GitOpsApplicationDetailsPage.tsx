import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface DriftItem {
  id: string;
  resource_identity: string;
  drift_type: string;
  difference_summary: string;
  severity: string;
  resolution_status: string;
}

export function GitOpsApplicationDetailsPage() {
  const { appId } = useParams<{ appId: string }>();
  const { activeOrg } = useAuth();
  const [drifts, setDrifts] = useState<DriftItem[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeOrg || !appId) return;
    setError(null);
    try {
      setDrifts(await apiRequest<DriftItem[]>(`/gitops/applications/${appId}/drift?org_id=${activeOrg.id}`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load drift records.");
    }
  }, [activeOrg, appId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleReconcile = async (previewOnly: boolean) => {
    if (!activeOrg || !appId) return;
    if (!previewOnly && !window.confirm("Apply GitOps reconciliation for this application?")) return;
    setError(null);
    try {
      const res = await apiRequest<{ status: string; execution_mode: string }>(
        `/gitops/applications/${appId}/reconcile?org_id=${activeOrg.id}`,
        { method: "POST", body: JSON.stringify({ preview_only: previewOnly, approve: !previewOnly }) }
      );
      setMessage(`Reconciliation ${res.status} (mode=${res.execution_mode}).`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reconciliation failed.");
    }
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-slate-900">GitOps Application Details</h1>
        <div className="flex gap-2">
          <button type="button" onClick={() => void handleReconcile(true)} className="rounded-lg border bg-white px-3 py-1.5 text-xs font-medium">
            Preview Reconciliation
          </button>
          <button type="button" onClick={() => void handleReconcile(false)} className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white">
            Approve & Reconcile
          </button>
        </div>
      </div>
      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      {message && <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700">{message}</div>}
      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Resource</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">Summary</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {drifts.length === 0 ? (
              <tr><td colSpan={4} className="px-4 py-8 text-center text-slate-500">No drift records.</td></tr>
            ) : (
              drifts.map((d) => (
                <tr key={d.id}>
                  <td className="px-4 py-3 font-mono text-xs">{d.resource_identity}</td>
                  <td className="px-4 py-3 text-xs">{d.drift_type}</td>
                  <td className="px-4 py-3 text-xs">{d.difference_summary}</td>
                  <td className="px-4 py-3 text-xs">{d.resolution_status}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
