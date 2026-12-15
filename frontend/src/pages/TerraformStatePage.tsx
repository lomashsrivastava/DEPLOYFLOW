import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface WorkspaceItem {
  id: string;
  name: string;
}

interface StateMetaItem {
  id: string;
  serial: number;
  state_hash: string;
  created_at: string;
}

export function TerraformStatePage() {
  const { activeOrg } = useAuth();
  const [workspaces, setWorkspaces] = useState<WorkspaceItem[]>([]);
  const [selectedWs, setSelectedWs] = useState("");
  const [states, setStates] = useState<StateMetaItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  const loadWorkspaces = useCallback(async () => {
    if (!activeOrg) return;
    setError(null);
    try {
      const list = await apiRequest<WorkspaceItem[]>(`/terraform/workspaces?org_id=${activeOrg.id}`);
      setWorkspaces(list);
      if (list.length > 0 && !selectedWs) setSelectedWs(list[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load workspaces.");
    }
  }, [activeOrg, selectedWs]);

  const loadStates = useCallback(async () => {
    if (!activeOrg || !selectedWs) return;
    setError(null);
    try {
      setStates(await apiRequest<StateMetaItem[]>(`/terraform/workspaces/${selectedWs}/state?org_id=${activeOrg.id}`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load state metadata.");
    }
  }, [activeOrg, selectedWs]);

  useEffect(() => {
    void loadWorkspaces();
  }, [loadWorkspaces]);

  useEffect(() => {
    void loadStates();
  }, [loadStates]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Terraform Encrypted State</h1>
          <p className="text-sm text-slate-600">State blobs are encrypted with MultiFernet; only serial and SHA-256 metadata are exposed.</p>
        </div>
        <select
          value={selectedWs}
          onChange={(e) => setSelectedWs(e.target.value)}
          className="rounded-lg border bg-white px-3 py-2 text-sm"
        >
          {workspaces.map((ws) => (
            <option key={ws.id} value={ws.id}>{ws.name}</option>
          ))}
        </select>
      </div>

      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}

      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Serial</th>
              <th className="px-4 py-3">State SHA-256</th>
              <th className="px-4 py-3">Recorded At</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {states.length === 0 ? (
              <tr><td colSpan={3} className="px-4 py-8 text-center text-slate-500">No encrypted state revisions recorded.</td></tr>
            ) : (
              states.map((s) => (
                <tr key={s.id}>
                  <td className="px-4 py-3 font-medium">#{s.serial}</td>
                  <td className="px-4 py-3 font-mono text-xs">{s.state_hash}</td>
                  <td className="px-4 py-3 text-xs text-slate-500">{new Date(s.created_at).toLocaleString()}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
