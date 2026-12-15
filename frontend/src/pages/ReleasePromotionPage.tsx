import { FormEvent, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

export function ReleasePromotionPage() {
  const { activeOrg } = useAuth();
  const [releaseId, setReleaseId] = useState("");
  const [targetEnvId, setTargetEnvId] = useState("");
  const [comment, setComment] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const handlePromote = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeOrg || !releaseId.trim() || !targetEnvId.trim()) return;
    const res = await apiRequest<{ status: string }>(`/releases/${releaseId.trim()}/promote?org_id=${activeOrg.id}`, {
      method: "POST",
      body: JSON.stringify({ target_environment_id: targetEnvId.trim(), comment: comment || undefined }),
    });
    setStatusMsg(`Promotion status: ${res.status}`);
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Promote Release</h1>
        <p className="text-sm text-slate-600">Promote a verified digest across environments with approval & security gate checks.</p>
      </div>
      <form onSubmit={handlePromote} className="max-w-lg space-y-3 rounded-xl border bg-white p-4">
        <input
          value={releaseId}
          onChange={(e) => setReleaseId(e.target.value)}
          placeholder="Release ID (UUID)"
          className="w-full rounded-lg border px-3 py-2 text-sm"
        />
        <input
          value={targetEnvId}
          onChange={(e) => setTargetEnvId(e.target.value)}
          placeholder="Target Environment ID (UUID)"
          className="w-full rounded-lg border px-3 py-2 text-sm"
        />
        <input
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          placeholder="Promotion comment"
          className="w-full rounded-lg border px-3 py-2 text-sm"
        />
        <button type="submit" className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white">
          Promote
        </button>
      </form>
      {statusMsg && <p className="text-sm font-medium text-slate-700">{statusMsg}</p>}
    </div>
  );
}
