import { useCallback, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, ShieldCheck, XCircle } from "lucide-react";
import { ApiError, apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { Deployment, DeploymentEnvironment } from "../types";

export function ApprovalsPage() {
  const { activeOrg, user } = useAuth();
  const [pending, setPending] = useState<Deployment[]>([]);
  const [environments, setEnvironments] = useState<DeploymentEnvironment[]>([]);
  const [comments, setComments] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const isApprover = activeOrg?.role === "owner" || activeOrg?.role === "admin";

  const loadPending = useCallback(async () => {
    if (!activeOrg) return;
    try {
      const [p, e] = await Promise.all([
        apiRequest<Deployment[]>(`/approvals/pending?org_id=${activeOrg.id}`),
        apiRequest<DeploymentEnvironment[]>(`/environments?org_id=${activeOrg.id}`),
      ]);
      setPending(p); setEnvironments(e);
    } catch (err) { setError(err instanceof ApiError ? err.message : "Failed to load approvals."); }
  }, [activeOrg]);

  useEffect(() => { void loadPending(); }, [loadPending]);

  const handleDecision = async (id: string, action: "approve" | "reject") => {
    if (!activeOrg) return;
    await apiRequest<Deployment>(`/deployments/${id}/${action}?org_id=${activeOrg.id}`, {
      method: "POST",
      body: JSON.stringify({ comment: comments[id] || null }),
    });
    setBanner(`Deployment ${action}d.`);
    await loadPending();
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold text-slate-900">Deployment Approvals</h1></div>
      {error && <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"><AlertCircle className="h-4 w-4" /><span>{error}</span></div>}
      {banner && <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700"><CheckCircle2 className="h-4 w-4" /><span>{banner}</span></div>}
      {pending.length === 0 ? (
        <div className="rounded-xl border border-dashed bg-white p-10 text-center"><ShieldCheck className="mx-auto mb-2 h-8 w-8 text-slate-400" /><p>No pending approvals</p></div>
      ) : (
        <div className="space-y-4">
          {pending.map((dep) => {
            const env = environments.find((e) => e.id === dep.environment_id);
            const isSelf = user?.id === dep.deployed_by && !(env?.allow_self_approval ?? false);
            return (
              <div key={dep.id} className="space-y-3 rounded-xl border bg-white p-5">
                <div className="font-semibold">{env?.name ?? dep.environment_id} ({dep.approval_status})</div>
                <p className="font-mono text-xs text-slate-600">{dep.canonical_image_ref ?? dep.image_digest}</p>
                {isSelf && <p className="rounded bg-amber-50 px-3 py-1.5 text-xs text-amber-800">You requested this deployment. Another Admin or Owner must approve it.</p>}
                {isApprover && (
                  <div className="flex gap-2">
                    <input placeholder="Comment" value={comments[dep.id] ?? ""} onChange={(e) => setComments((p) => ({ ...p, [dep.id]: e.target.value }))} className="flex-1 rounded border px-3 py-1.5 text-xs" />
                    <button type="button" disabled={isSelf} onClick={() => void handleDecision(dep.id, "approve")} className="inline-flex items-center gap-1 rounded bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-50"><CheckCircle2 className="h-3.5 w-3.5" /> Approve</button>
                    <button type="button" onClick={() => void handleDecision(dep.id, "reject")} className="inline-flex items-center gap-1 rounded bg-red-600 px-3 py-1.5 text-xs font-semibold text-white"><XCircle className="h-3.5 w-3.5" /> Reject</button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
