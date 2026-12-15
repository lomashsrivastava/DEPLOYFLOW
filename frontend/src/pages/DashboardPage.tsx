import { useEffect, useState } from "react";
import { GitBranch, Layers, Rocket, Users, Workflow } from "lucide-react";
import { ApiError, apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { DashboardSummary } from "../types";

export function DashboardPage() {
  const { activeOrg } = useAuth();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!activeOrg) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    apiRequest<DashboardSummary>(`/organizations/${activeOrg.id}/dashboard`)
      .then(setSummary)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load dashboard."))
      .finally(() => setLoading(false));
  }, [activeOrg]);

  if (loading) {
    return <div className="text-sm text-slate-500">Loading organization metrics...</div>;
  }

  if (error) {
    return (
      <div role="alert" className="p-4 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">
        {error}
      </div>
    );
  }

  if (!summary) {
    return <div className="text-sm text-slate-500">Select or create an organization to begin.</div>;
  }

  const cards = [
    { label: "Team Members", value: summary.member_count, icon: Users, color: "text-blue-600 bg-blue-50" },
    { label: "Repositories", value: summary.repository_count, icon: GitBranch, color: "text-indigo-600 bg-indigo-50" },
    { label: "Pipelines", value: summary.pipeline_count, icon: Workflow, color: "text-emerald-600 bg-emerald-50" },
    { label: "Environments", value: summary.environment_count, icon: Layers, color: "text-amber-600 bg-amber-50" },
    { label: "Deployments", value: summary.deployment_count, icon: Rocket, color: "text-purple-600 bg-purple-50" },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">Control Center</h2>
        <p className="text-sm text-slate-500">Overview for {summary.organization_name}</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-medium uppercase tracking-wider text-slate-500">{card.label}</span>
                <div className={`p-2 rounded-lg ${card.color}`}>
                  <Icon className="w-4 h-4" />
                </div>
              </div>
              <div className="text-2xl font-bold text-slate-900">{card.value}</div>
            </div>
          );
        })}
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm">
        <div className="px-6 py-4 border-b border-slate-200">
          <h3 className="text-base font-semibold text-slate-900">Recent Organization Activity</h3>
        </div>
        {summary.recent_audit_events.length === 0 ? (
          <div className="p-6 text-sm text-slate-500">No organization audit events recorded yet.</div>
        ) : (
          <ul className="divide-y divide-slate-100">
            {summary.recent_audit_events.map((ev) => (
              <li key={ev.id} className="px-6 py-3.5 flex items-center justify-between text-sm">
                <div>
                  <span className="font-mono text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700 mr-2">
                    {ev.action}
                  </span>
                  <span className="text-slate-600">{ev.resource_type}</span>
                </div>
                <span className="text-xs text-slate-400">
                  {new Date(ev.created_at).toLocaleString()}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
