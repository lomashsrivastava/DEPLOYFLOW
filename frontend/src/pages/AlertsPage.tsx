import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { AlertEventEntry } from "../types";

export function AlertsPage() {
  const { activeOrg } = useAuth();
  const [events, setEvents] = useState<AlertEventEntry[]>([]);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setEvents(await apiRequest<AlertEventEntry[]>(`/observability/alerts/events?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => { void load(); }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Alert Management</h1>
      <div className="space-y-3">
        {events.map((e) => (
          <div key={e.id} className="flex items-center justify-between rounded-xl border bg-white p-4">
            <div>
              <div className="font-semibold">{e.title} ({e.severity})</div>
              <p className="text-xs text-slate-600">{e.summary} — status: {e.status}</p>
            </div>
            <div className="flex gap-2">
              {e.status === "firing" && <button type="button" onClick={() => void apiRequest(`/observability/alerts/events/${e.id}/acknowledge?org_id=${activeOrg.id}`, { method: "POST" }).then(load)} className="rounded border px-2.5 py-1 text-xs">Acknowledge</button>}
              {e.status !== "resolved" && <button type="button" onClick={() => void apiRequest(`/observability/alerts/events/${e.id}/resolve?org_id=${activeOrg.id}`, { method: "POST" }).then(load)} className="rounded bg-emerald-600 px-2.5 py-1 text-xs text-white">Resolve</button>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
