import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface PlanDetail {
  id: string;
  workspace_name: string;
  action: string;
  status: string;
  policy_passed: boolean;
  plan_hash: string | null;
  plan_output: string | null;
  logs: string | null;
  resources_added: number;
  resources_changed: number;
  resources_destroyed: number;
}

export function TerraformPlanDetailsPage() {
  const { planId } = useParams<{ planId: string }>();
  const { activeOrg } = useAuth();
  const [plan, setPlan] = useState<PlanDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeOrg || !planId) return;
    setLoading(true);
    setError(null);
    try {
      setPlan(await apiRequest<PlanDetail>(`/terraform/plans/${planId}?org_id=${activeOrg.id}`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load Terraform plan.");
    } finally {
      setLoading(false);
    }
  }, [activeOrg, planId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleApprove = async () => {
    if (!activeOrg || !planId) return;
    setError(null);
    try {
      const updated = await apiRequest<PlanDetail>(`/terraform/plans/${planId}/approve?org_id=${activeOrg.id}`, {
        method: "POST",
        body: JSON.stringify({ comment: "Approved via UI" }),
      });
      setPlan(updated);
      setMessage("Plan approved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval failed.");
    }
  };

  const handleApply = async () => {
    if (!activeOrg || !planId) return;
    if (!window.confirm("Apply this approved Terraform plan?")) return;
    setError(null);
    try {
      const updated = await apiRequest<PlanDetail>(`/terraform/plans/${planId}/apply?org_id=${activeOrg.id}`, {
        method: "POST",
      });
      setPlan(updated);
      setMessage("Plan applied.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Apply failed.");
    }
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">Terraform Plan Details</h1>
      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      {message && <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700">{message}</div>}
      {loading ? (
        <p className="text-sm text-slate-500">Loading plan...</p>
      ) : plan ? (
        <div className="space-y-4 rounded-xl border bg-white p-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="font-semibold text-slate-900">
                {plan.workspace_name} — {plan.action} ({plan.status})
              </p>
              <p className="text-xs text-slate-600">
                +{plan.resources_added} / ~{plan.resources_changed} / -{plan.resources_destroyed} | Hash:{" "}
                {plan.plan_hash?.slice(0, 16) ?? "-"}
              </p>
            </div>
            <div className="flex gap-2">
              {plan.status === "pending_approval" && plan.policy_passed && (
                <button type="button" onClick={() => void handleApprove()} className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white">
                  Approve Plan
                </button>
              )}
              {plan.status === "approved" && (
                <button type="button" onClick={() => void handleApply()} className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white">
                  Apply Plan
                </button>
              )}
            </div>
          </div>
          <pre className="overflow-x-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-100">
            {plan.plan_output ?? "No plan output."}
          </pre>
        </div>
      ) : (
        <p className="text-sm text-slate-500">Plan not found.</p>
      )}
    </div>
  );
}
