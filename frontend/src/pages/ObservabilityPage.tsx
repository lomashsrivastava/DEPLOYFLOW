import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Activity } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { ObservabilityMetricsSummary } from "../types";

export function ObservabilityPage() {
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
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Observability Overview</h1>
          <p className="text-sm text-slate-600">Metrics, redacted centralized logs, distributed traces, alerts, and SLO error budgets.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/observability/metrics" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">Metrics</Link>
          <Link to="/observability/logs" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">Logs</Link>
          <Link to="/observability/traces" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">Traces</Link>
          <Link to="/observability/alerts" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">Alerts</Link>
          <Link to="/observability/slos" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">SLOs</Link>
        </div>
      </div>

      {metrics ? (
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <div className="rounded-xl border bg-white p-4"><p className="text-xs text-slate-500">Pipeline Success Rate</p><p className="mt-1 text-2xl font-bold">{metrics.pipeline_success_rate}%</p></div>
          <div className="rounded-xl border bg-white p-4"><p className="text-xs text-slate-500">Deployment Success</p><p className="mt-1 text-2xl font-bold">{metrics.deployment_success_rate}%</p></div>
          <div className="rounded-xl border bg-white p-4"><p className="text-xs text-slate-500">Verified Builds</p><p className="mt-1 text-2xl font-bold">{metrics.builds_verified_total}/{metrics.builds_total}</p></div>
          <div className="rounded-xl border bg-white p-4"><p className="text-xs text-slate-500">Firing Alerts</p><p className="mt-1 text-2xl font-bold text-red-600">{metrics.alerts_firing_total}</p></div>
        </div>
      ) : (
        <div className="rounded-xl border bg-white p-8 text-center text-sm text-slate-500"><Activity className="mx-auto mb-2 h-6 w-6" /> Loading metrics...</div>
      )}
    </div>
  );
}
