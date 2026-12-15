import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface RollbackItem {
  id: string;
  trigger_mode: string;
  reason: string;
  status: string;
  created_at: string;
}

export function RollbackPage() {
  const { activeOrg } = useAuth();
  const [rollbacks, setRollbacks] = useState<RollbackItem[]>([]);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setRollbacks(await apiRequest<RollbackItem[]>(`/rollbacks?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Rollbacks</h1>
        <p className="text-sm text-slate-600">Manual and policy-triggered automatic rollbacks to known-good immutable digests.</p>
      </div>
      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Mode</th>
              <th className="px-4 py-3">Reason</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Timestamp</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {rollbacks.length === 0 ? (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-slate-500">
                  No rollbacks recorded.
                </td>
              </tr>
            ) : (
              rollbacks.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-3 text-xs font-medium">{r.trigger_mode}</td>
                  <td className="px-4 py-3 text-xs">{r.reason}</td>
                  <td className="px-4 py-3 text-xs">{r.status}</td>
                  <td className="px-4 py-3 text-xs text-slate-500">{new Date(r.created_at).toLocaleString()}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
