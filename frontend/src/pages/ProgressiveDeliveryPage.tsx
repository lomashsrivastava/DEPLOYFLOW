import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface ProgressiveItem {
  id: string;
  strategy: string;
  traffic_percentage: number;
  health_status: string;
  promotion_status: string;
  execution_mode: string;
  steps_json: number[];
}

export function ProgressiveDeliveryPage() {
  const { activeOrg } = useAuth();
  const [items, setItems] = useState<ProgressiveItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setLoading(true);
    setError(null);
    try {
      setItems(await apiRequest<ProgressiveItem[]>(`/progressive/deployments?org_id=${activeOrg.id}`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load progressive deployments.");
    } finally {
      setLoading(false);
    }
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  const handlePromote = async (id: string) => {
    if (!activeOrg) return;
    setError(null);
    try {
      const res = await apiRequest<ProgressiveItem>(`/progressive/deployments/${id}/promote?org_id=${activeOrg.id}`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      setMessage(`Promoted to ${res.traffic_percentage}% (${res.promotion_status}).`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Promotion blocked.");
    }
  };

  const handleRollback = async (id: string) => {
    if (!activeOrg) return;
    if (!window.confirm("Roll back this progressive deployment?")) return;
    setError(null);
    try {
      await apiRequest(`/progressive/deployments/${id}/rollback?org_id=${activeOrg.id}`, {
        method: "POST",
        body: JSON.stringify({ reason: "Manual progressive rollback" }),
      });
      setMessage("Progressive deployment rolled back.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Rollback failed.");
    }
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Progressive Delivery</h1>
        <p className="text-sm text-slate-600">Rolling, Blue-Green, and Canary traffic shifting gated by health telemetry and security policies.</p>
      </div>
      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      {message && <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700">{message}</div>}
      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Strategy</th>
              <th className="px-4 py-3">Traffic</th>
              <th className="px-4 py-3">Health</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Mode</th>
              <th className="px-4 py-3">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {loading ? (
              <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">Loading progressive deployments...</td></tr>
            ) : items.length === 0 ? (
              <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">No progressive deployments found.</td></tr>
            ) : (
              items.map((p) => (
                <tr key={p.id}>
                  <td className="px-4 py-3 font-medium">{p.strategy}</td>
                  <td className="px-4 py-3 text-xs">{p.traffic_percentage}%</td>
                  <td className="px-4 py-3 text-xs">{p.health_status}</td>
                  <td className="px-4 py-3 text-xs">{p.promotion_status}</td>
                  <td className="px-4 py-3 text-xs">{p.execution_mode}</td>
                  <td className="px-4 py-3 flex gap-2">
                    <button type="button" onClick={() => void handlePromote(p.id)} className="rounded border px-2 py-1 text-xs">
                      Promote
                    </button>
                    <button type="button" onClick={() => void handleRollback(p.id)} className="rounded border border-red-300 px-2 py-1 text-xs text-red-700">
                      Rollback
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
