import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface TraceItem {
  trace_id: string;
  correlation_id: string;
  services: string[];
  span_count: number;
  latest_at: string;
}

export function TraceExplorerPage() {
  const { activeOrg } = useAuth();
  const [traces, setTraces] = useState<TraceItem[]>([]);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setTraces(await apiRequest<TraceItem[]>(`/observability/traces?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => { void load(); }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Trace Explorer</h1>
      <div className="space-y-2">
        {traces.map((t) => (
          <div key={t.trace_id} className="rounded-lg border bg-white p-4 text-xs font-mono">
            Trace {t.trace_id} • Spans: {t.span_count} • Services: {t.services.join(", ")}
          </div>
        ))}
      </div>
    </div>
  );
}
