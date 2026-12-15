import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface WorkspaceItem {
  id: string;
  name: string;
  backend_type: string;
  terraform_version: string;
  locking_supported: boolean;
  state_encrypted: boolean;
}

interface PlanItem {
  id: string;
  workspace_id: string | null;
  action: string;
  status: string;
  policy_passed: boolean;
  plan_hash: string | null;
  created_at: string;
}

export function TerraformWorkspacePage() {
  const { workspaceId } = useParams<{ workspaceId: string }>();
  const { activeOrg } = useAuth();
  const [workspace, setWorkspace] = useState<WorkspaceItem | null>(null);
  const [plans, setPlans] = useState<PlanItem[]>([]);
  const [hclContent, setHclContent] = useState('resource "aws_vpc" "main" {\n  cidr_block = "10.0.0.0/16"\n}');
  const [action, setAction] = useState<"fmt" | "validate" | "plan" | "destroy">("plan");
  const [destroyConfirmed, setDestroyConfirmed] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeOrg || !workspaceId) return;
    setLoading(true);
    setError(null);
    try {
      const [wsList, allPlans] = await Promise.all([
        apiRequest<WorkspaceItem[]>(`/terraform/workspaces?org_id=${activeOrg.id}`),
        apiRequest<PlanItem[]>(`/terraform/plans?org_id=${activeOrg.id}`),
      ]);
      setWorkspace(wsList.find((w) => w.id === workspaceId) ?? null);
      setPlans(allPlans.filter((p) => p.workspace_id === workspaceId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load workspace.");
    } finally {
      setLoading(false);
    }
  }, [activeOrg, workspaceId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handlePlan = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeOrg || !workspaceId) return;
    setError(null);
    setMessage(null);
    try {
      const created = await apiRequest<PlanItem>(
        `/terraform/workspaces/${workspaceId}/plan?org_id=${activeOrg.id}`,
        {
          method: "POST",
          body: JSON.stringify({ action, hcl_content: hclContent, destroy_confirmed: destroyConfirmed }),
        }
      );
      setMessage(`Created ${created.action} (${created.status}).`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Plan execution failed.");
    }
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">
          {workspace ? `Workspace: ${workspace.name}` : "Terraform Workspace"}
        </h1>
        {workspace && (
          <p className="text-sm text-slate-600">
            Backend: {workspace.backend_type} | Terraform {workspace.terraform_version} | State Encrypted:{" "}
            {workspace.state_encrypted ? "Yes" : "No"}
          </p>
        )}
      </div>

      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      {message && <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700">{message}</div>}

      <form onSubmit={handlePlan} className="space-y-3 rounded-xl border bg-white p-4">
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={action}
            onChange={(e) => setAction(e.target.value as "fmt" | "validate" | "plan" | "destroy")}
            className="rounded-lg border px-3 py-1.5 text-sm"
          >
            <option value="plan">plan</option>
            <option value="validate">validate</option>
            <option value="fmt">fmt</option>
            <option value="destroy">destroy</option>
          </select>
          {action === "destroy" && (
            <label className="flex items-center gap-2 text-xs text-red-700">
              <input type="checkbox" checked={destroyConfirmed} onChange={(e) => setDestroyConfirmed(e.target.checked)} />
              Confirm destroy plan
            </label>
          )}
          <button type="submit" className="rounded-lg bg-slate-900 px-4 py-1.5 text-sm font-medium text-white">
            Run {action}
          </button>
        </div>
        <textarea
          rows={5}
          value={hclContent}
          onChange={(e) => setHclContent(e.target.value)}
          className="w-full rounded-lg border p-2 font-mono text-xs"
        />
      </form>

      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Action</th>
              <th className="px-4 py-3">Policy</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {loading ? (
              <tr><td colSpan={4} className="px-4 py-6 text-center text-slate-500">Loading plans...</td></tr>
            ) : plans.length === 0 ? (
              <tr><td colSpan={4} className="px-4 py-6 text-center text-slate-500">No plans recorded for this workspace.</td></tr>
            ) : (
              plans.map((p) => (
                <tr key={p.id}>
                  <td className="px-4 py-3 font-medium">{p.action}</td>
                  <td className="px-4 py-3 text-xs">{p.policy_passed ? "Passed" : "Blocked"}</td>
                  <td className="px-4 py-3 text-xs">{p.status}</td>
                  <td className="px-4 py-3 text-xs">
                    <Link to={`/infrastructure/plans/${p.id}`} className="text-blue-600 hover:underline">
                      Inspect Plan
                    </Link>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
