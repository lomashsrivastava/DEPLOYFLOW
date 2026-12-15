import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface WorkspaceItem {
  id: string;
  name: string;
}

interface DriftItem {
  id: string;
  drifted: boolean;
  resources_drifted: number;
  drift_summary: string;
  remediation_recommendation: string;
  checked_at: string;
}

export function InfrastructureDriftPage() {
  const { activeOrg } = useAuth();
  const [workspaces, setWorkspaces] = useState<WorkspaceItem[]>([]);
  const [selectedWs, setSelectedWs] = useState("");
  const [checks, setChecks] = useState<DriftItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  const loadWorkspaces = useCallback(async () => {
    if (!activeOrg) return;
    try {
      const list = await apiRequest<WorkspaceItem[]>(`/terraform/workspaces?org_id=${activeOrg.id}`);
      setWorkspaces(list);
      if (list.length > 0 && !selectedWs) setSelectedWs(list[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load workspaces.");
    }
  }, [activeOrg, selectedWs]);

  const loadChecks = useCallback(async () => {
    if (!activeOrg || !selectedWs) return;
    try {
      setChecks(await apiRequest<DriftItem[]>(`/terraform/workspaces/${selectedWs}/drift-checks?org_id=${activeOrg.id}`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load drift checks.");
    }
  }, [activeOrg, selectedWs]);

  useEffect(() => {
    void loadWorkspaces();
  }, [loadWorkspaces]);

  useEffect(() => {
    void loadChecks();
  }, [loadChecks]);

  const runCheck = async () => {
    if (!activeOrg || !selectedWs) return;
    setError(null);
    try {
      await apiRequest(`/terraform/workspaces/${selectedWs}/drift-check?org_id=${activeOrg.id}`, {
        method: "POST",
        body: JSON.stringify({ simulate_drifted: false, resources_drifted: 0 }),
      });
      await loadChecks();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Drift check failed.");
    }
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Infrastructure Drift Detection</h1>
          <p className="text-sm text-slate-600">Run drift checks and review remediation guidance per workspace.</p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={selectedWs}
            onChange={(e) => setSelectedWs(e.target.value)}
            className="rounded-lg border bg-white px-3 py-2 text-sm"
          >
            {workspaces.map((ws) => (
              <option key={ws.id} value={ws.id}>{ws.name}</option>
            ))}
          </select>
          <button type="button" onClick={() => void runCheck()} disabled={!selectedWs} className="rounded-lg bg-slate-900 px-3 py-2 text-xs font-medium text-white disabled:opacity-50">
            Run Drift Check
          </button>
        </div>
      </div>

      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}

      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Drifted</th>
              <th className="px-4 py-3">Summary</th>
              <th className="px-4 py-3">Recommendation</th>
              <th className="px-4 py-3">Checked</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {checks.length === 0 ? (
              <tr><td colSpan={4} className="px-4 py-8 text-center text-slate-500">No drift checks recorded.</td></tr>
            ) : (
              checks.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-3 text-xs font-semibold">{c.drifted ? `Yes (${c.resources_drifted})` : "No"}</td>
                  <td className="px-4 py-3 text-xs">{c.drift_summary}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">{c.remediation_recommendation}</td>
                  <td className="px-4 py-3 text-xs text-slate-500">{new Date(c.checked_at).toLocaleString()}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
