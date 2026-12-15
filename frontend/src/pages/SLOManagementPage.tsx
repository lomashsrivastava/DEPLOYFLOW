import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { SLODefinitionEntry } from "../types";

export function SLOManagementPage() {
  const { activeOrg } = useAuth();
  const [slos, setSlos] = useState<SLODefinitionEntry[]>([]);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setSlos(await apiRequest<SLODefinitionEntry[]>(`/observability/slos?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => { void load(); }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">SLO & Error Budgets</h1>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {slos.map((s) => (
          <div key={s.id} className="rounded-xl border bg-white p-5 space-y-1">
            <div className="flex justify-between font-semibold">
              <span>{s.name} ({s.service_name})</span>
              <span className={`text-xs rounded-full px-2 py-0.5 ${s.breached ? "bg-red-50 text-red-700" : "bg-emerald-50 text-emerald-700"}`}>
                {s.breached ? "BREACHED" : "HEALTHY"}
              </span>
            </div>
            <p className="text-xs text-slate-600">Target: {s.target_percentage}% • Error Budget Remaining: {s.error_budget_remaining}%</p>
          </div>
        ))}
      </div>
    </div>
  );
}
