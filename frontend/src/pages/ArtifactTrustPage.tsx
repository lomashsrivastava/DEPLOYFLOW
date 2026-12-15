import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface ProvenanceItem {
  id: string;
  image_id: string;
  image_digest: string;
  source_repository: string;
  slsa_level_claimed: string;
  verification_status: string;
  sbom_ref: string | null;
}

export function ArtifactTrustPage() {
  const { activeOrg } = useAuth();
  const [items, setItems] = useState<ProvenanceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setLoading(true);
    setError(null);
    try {
      setItems(await apiRequest<ProvenanceItem[]>(`/supply-chain/provenances?org_id=${activeOrg.id}`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load provenance records.");
    } finally {
      setLoading(false);
    }
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Artifact Trust & Supply-Chain Provenance</h1>
        <p className="text-sm text-slate-600">SLSA-aligned provenance, Cosign signatures, SBOM linkage, and trust policy decisions.</p>
      </div>
      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Repository</th>
              <th className="px-4 py-3">Digest</th>
              <th className="px-4 py-3">SLSA Level</th>
              <th className="px-4 py-3">Verification</th>
              <th className="px-4 py-3">SBOM</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {loading ? (
              <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-500">Loading provenance records...</td></tr>
            ) : items.length === 0 ? (
              <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-500">No artifact provenance records generated yet.</td></tr>
            ) : (
              items.map((p) => (
                <tr key={p.id}>
                  <td className="px-4 py-3 font-medium">{p.source_repository}</td>
                  <td className="px-4 py-3 font-mono text-xs">{p.image_digest.slice(0, 24)}...</td>
                  <td className="px-4 py-3 text-xs">{p.slsa_level_claimed}</td>
                  <td className="px-4 py-3 text-xs font-semibold">{p.verification_status}</td>
                  <td className="px-4 py-3 text-xs">{p.sbom_ref ?? "Missing"}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
