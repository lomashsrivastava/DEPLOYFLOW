import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface PlanItem {
  id: string;
  workspace_name: string;
  action: string;
  status: string;
  policy_passed: boolean;
}

export function InfrastructureApprovalPage() {
  const { activeOrg } = useAuth();
  const [plans, setPlans] = useState<PlanItem[]>([]);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setPlans(await apiRequest<PlanItem[]>(`/terraform/plans?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Infrastructure Plan Approvals</h1>
      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Workspace</th>
              <th className="px-4 py-3">Action</th>
              <th className="px-4 py-3">Policy</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {plans.length === 0 ? (
              <tr><td colSpan={4} className="px-4 py-8 text-center text-slate-500">No infrastructure plans found.</td></tr>
            ) : (
              plans.map((p) => (
                <tr key={p.id}>
                  <td className="px-4 py-3 font-medium">{p.workspace_name}</td>
                  <td className="px-4 py-3 text-xs">{p.action}</td>
                  <td className="px-4 py-3 text-xs">{p.policy_passed ? "Passed" : "Blocked"}</td>
                  <td className="px-4 py-3 text-xs">{p.status}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
