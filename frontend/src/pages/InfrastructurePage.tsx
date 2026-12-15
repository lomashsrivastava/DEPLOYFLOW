import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface WorkspaceItem {
  id: string;
  name: string;
  backend_type: string;
  terraform_version: string;
}

export function InfrastructurePage() {
  const { activeOrg } = useAuth();
  const [workspaces, setWorkspaces] = useState<WorkspaceItem[]>([]);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setWorkspaces(await apiRequest<WorkspaceItem[]>(`/terraform/workspaces?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Infrastructure (Terraform)</h1>
          <p className="text-sm text-slate-600">Isolated workspaces, policy-checked plans, explicit approvals, encrypted state, and drift detection.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/infrastructure/approvals" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">Approvals</Link>
          <Link to="/infrastructure/state" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">State</Link>
          <Link to="/infrastructure/drift" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">Drift</Link>
          <Link to="/infrastructure/modules" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">Modules</Link>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {workspaces.length === 0 ? (
          <div className="rounded-xl border bg-white p-6 text-sm text-slate-500">No Terraform workspaces created yet.</div>
        ) : (
          workspaces.map((ws) => (
            <Link key={ws.id} to={`/infrastructure/workspaces/${ws.id}`} className="rounded-xl border bg-white p-4 hover:border-blue-400">
              <p className="font-semibold text-slate-900">{ws.name}</p>
              <p className="mt-1 text-xs text-slate-600">Backend: {ws.backend_type} | Terraform {ws.terraform_version}</p>
            </Link>
          ))
        )}
      </div>
    </div>
  );
}
