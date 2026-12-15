import { useEffect, useState } from "react";
import { ApiError, apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { AuditEvent } from "../types";

export function AuditLogsPage() {
  const { activeOrg } = useAuth();
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!activeOrg) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    apiRequest<AuditEvent[]>(`/organizations/${activeOrg.id}/audit-events`)
      .then(setEvents)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load audit logs."))
      .finally(() => setLoading(false));
  }, [activeOrg]);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">Audit Logs</h2>
        <p className="text-sm text-slate-500">Immutable security & activity trail for {activeOrg?.name}</p>
      </div>

      {error && (
        <div role="alert" className="p-3 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        {loading ? (
          <div className="p-6 text-sm text-slate-500">Loading audit events...</div>
        ) : events.length === 0 ? (
          <div className="p-6 text-sm text-slate-500">No audit events recorded for this organization yet.</div>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-6 py-3">Timestamp</th>
                <th className="px-6 py-3">Action</th>
                <th className="px-6 py-3">Resource</th>
                <th className="px-6 py-3">IP Address</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {events.map((ev) => (
                <tr key={ev.id}>
                  <td className="px-6 py-3 text-xs text-slate-500 whitespace-nowrap">
                    {new Date(ev.created_at).toLocaleString()}
                  </td>
                  <td className="px-6 py-3">
                    <span className="font-mono text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-800">
                      {ev.action}
                    </span>
                  </td>
                  <td className="px-6 py-3 text-slate-700">
                    {ev.resource_type} {ev.resource_id ? `(${ev.resource_id.slice(0, 8)}...)` : ""}
                  </td>
                  <td className="px-6 py-3 font-mono text-xs text-slate-500">{ev.ip_address ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
