import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface DoraData {
  window_days: number;
  data_available: boolean;
  deployment_frequency_per_day: number | null;
  lead_time_minutes_avg: number | null;
  change_failure_rate_pct: number | null;
  mttr_minutes_avg: number | null;
  sample_sizes: { deployments: number; pipeline_executions: number; rollbacks: number };
}

interface FinOpsData {
  data_available: boolean;
  total_cost_usd: number | null;
  cost_types_present: string[];
  idle_recommendations: string[];
  budget_alerts: string[];
}

export function AnalyticsPage() {
  const { activeOrg } = useAuth();
  const [dora, setDora] = useState<DoraData | null>(null);
  const [finops, setFinops] = useState<FinOpsData | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setError(null);
    try {
      const [d, f] = await Promise.all([
        apiRequest<DoraData>(`/analytics/dora?org_id=${activeOrg.id}`),
        apiRequest<FinOpsData>(`/analytics/finops/summary?org_id=${activeOrg.id}`),
      ]);
      setDora(d);
      setFinops(f);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load analytics.");
    }
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">DORA Metrics & FinOps Analytics</h1>
        <p className="text-sm text-slate-600">Real event-derived DORA engineering metrics and FinOps budget/cost tracking.</p>
      </div>
      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      {dora && (
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <div className="rounded-xl border bg-white p-4">
            <p className="text-xs text-slate-500">Deploy Frequency / Day</p>
            <p className="mt-1 text-2xl font-bold">{dora.deployment_frequency_per_day ?? "Unavailable"}</p>
          </div>
          <div className="rounded-xl border bg-white p-4">
            <p className="text-xs text-slate-500">Lead Time (min)</p>
            <p className="mt-1 text-2xl font-bold">{dora.lead_time_minutes_avg ?? "Unavailable"}</p>
          </div>
          <div className="rounded-xl border bg-white p-4">
            <p className="text-xs text-slate-500">Change Failure Rate</p>
            <p className="mt-1 text-2xl font-bold">{dora.change_failure_rate_pct !== null ? `${dora.change_failure_rate_pct}%` : "Unavailable"}</p>
          </div>
          <div className="rounded-xl border bg-white p-4">
            <p className="text-xs text-slate-500">MTTR (min)</p>
            <p className="mt-1 text-2xl font-bold">{dora.mttr_minutes_avg ?? "Unavailable"}</p>
          </div>
        </div>
      )}
      {finops && (
        <div className="rounded-xl border bg-white p-4 space-y-2 text-sm">
          <h2 className="font-semibold text-slate-900">
            FinOps Summary {finops.cost_types_present.length > 0 ? `(${finops.cost_types_present.join(", ")})` : ""}
          </h2>
          <p className="text-slate-700">Total Cost: {finops.total_cost_usd !== null ? `$${finops.total_cost_usd}` : "No billing/sample data"}</p>
          {finops.budget_alerts.length > 0 && <p className="text-xs text-red-600">{finops.budget_alerts.join(" | ")}</p>}
          {finops.idle_recommendations.length > 0 && <p className="text-xs text-amber-700">{finops.idle_recommendations.join(" | ")}</p>}
        </div>
      )}
    </div>
  );
}
