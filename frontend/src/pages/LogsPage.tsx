import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { ObservabilityLogEntry } from "../types";

export function LogsPage() {
  const { activeOrg } = useAuth();
  const [logs, setLogs] = useState<ObservabilityLogEntry[]>([]);
  const [severity, setSeverity] = useState("");

  const load = useCallback(async () => {
    if (!activeOrg) return;
    const qs = severity ? `&severity=${severity}` : "";
    setLogs(await apiRequest<ObservabilityLogEntry[]>(`/observability/logs?org_id=${activeOrg.id}${qs}`));
  }, [activeOrg, severity]);

  useEffect(() => { void load(); }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-slate-900">Centralized Logs</h1>
        <select value={severity} onChange={(e) => setSeverity(e.target.value)} className="rounded border px-3 py-1.5 text-sm">
          <option value="">All severities</option><option value="info">info</option><option value="warn">warn</option><option value="error">error</option>
        </select>
      </div>
      <div className="space-y-2">
        {logs.map((l) => (
          <div key={l.id} className="rounded-lg border bg-white p-3 font-mono text-xs">
            <span className="font-semibold">[{l.severity}] {l.service_name}</span> (corr: {l.correlation_id.slice(0, 10)}) — {l.message}
          </div>
        ))}
      </div>
    </div>
  );
}
