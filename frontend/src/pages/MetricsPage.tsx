import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { ObservabilityMetricsSummary } from "../types";

export function MetricsPage() {
  const { activeOrg } = useAuth();
  const [metrics, setMetrics] = useState<ObservabilityMetricsSummary | null>(null);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setMetrics(await apiRequest<ObservabilityMetricsSummary>(`/observability/metrics?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => { void load(); }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Application Metrics</h1>
      {metrics && (
        <pre className="rounded-xl bg-slate-900 p-4 text-xs text-slate-100">{JSON.stringify(metrics, null, 2)}</pre>
      )}
    </div>
  );
}
