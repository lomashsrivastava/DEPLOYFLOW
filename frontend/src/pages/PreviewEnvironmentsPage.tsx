import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface PreviewItem {
  id: string;
  pr_number: number;
  branch: string;
  commit_sha: string;
  is_fork_pr: boolean;
  adapter_type: string;
  execution_mode: string;
  preview_url: string | null;
  status: string;
  cleanup_status: string;
  expires_at: string;
}

export function PreviewEnvironmentsPage() {
  const { activeOrg } = useAuth();
  const [previews, setPreviews] = useState<PreviewItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setLoading(true);
    setError(null);
    try {
      setPreviews(await apiRequest<PreviewItem[]>(`/previews?org_id=${activeOrg.id}`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load preview environments.");
    } finally {
      setLoading(false);
    }
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCleanup = async (id: string) => {
    if (!activeOrg) return;
    if (!window.confirm("Clean up this ephemeral preview environment?")) return;
    setError(null);
    try {
      const res = await apiRequest<PreviewItem>(`/previews/${id}/cleanup?org_id=${activeOrg.id}`, { method: "POST" });
      setMessage(`Preview PR #${res.pr_number} cleanup status: ${res.cleanup_status}.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Cleanup failed.");
    }
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Ephemeral Preview Environments</h1>
        <p className="text-sm text-slate-600">PR-triggered isolated preview environments with TTL expiration and idempotent cleanup.</p>
      </div>
      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      {message && <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700">{message}</div>}
      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">PR</th>
              <th className="px-4 py-3">Branch / SHA</th>
              <th className="px-4 py-3">Adapter / Mode</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Cleanup</th>
              <th className="px-4 py-3">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {loading ? (
              <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">Loading previews...</td></tr>
            ) : previews.length === 0 ? (
              <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">No preview environments active.</td></tr>
            ) : (
              previews.map((p) => (
                <tr key={p.id}>
                  <td className="px-4 py-3 font-medium">#{p.pr_number} {p.is_fork_pr ? "(fork)" : ""}</td>
                  <td className="px-4 py-3 font-mono text-xs">{p.branch} @ {p.commit_sha.slice(0, 8)}</td>
                  <td className="px-4 py-3 text-xs">{p.adapter_type} ({p.execution_mode})</td>
                  <td className="px-4 py-3 text-xs">{p.status}</td>
                  <td className="px-4 py-3 text-xs">{p.cleanup_status}</td>
                  <td className="px-4 py-3">
                    {p.status !== "cleaned" && (
                      <button type="button" onClick={() => void handleCleanup(p.id)} className="rounded border px-2 py-1 text-xs">
                        Cleanup
                      </button>
                    )}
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
