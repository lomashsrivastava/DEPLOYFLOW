import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface ReleaseItem {
  id: string;
  version_tag: string;
  image_digest: string;
  status: string;
  sbom_verified: boolean;
  is_current: boolean;
  created_at: string;
}

export function ReleasesPage() {
  const { activeOrg } = useAuth();
  const [releases, setReleases] = useState<ReleaseItem[]>([]);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setReleases(await apiRequest<ReleaseItem[]>(`/releases?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Releases</h1>
          <p className="text-sm text-slate-600">Immutable digest-pinned application releases and environment promotions.</p>
        </div>
        <div className="flex gap-2">
          <Link to="/releases/promote" className="rounded-lg bg-slate-900 px-3 py-2 text-xs font-medium text-white">
            Promote Release
          </Link>
          <Link to="/rollbacks" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">
            Rollbacks
          </Link>
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Version</th>
              <th className="px-4 py-3">Digest</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">SBOM</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {releases.length === 0 ? (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-slate-500">
                  No releases created yet.
                </td>
              </tr>
            ) : (
              releases.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-3 font-medium">
                    <Link to={`/releases/${r.id}`} className="text-blue-600 hover:underline">
                      {r.version_tag}
                    </Link>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{r.image_digest.slice(0, 24)}...</td>
                  <td className="px-4 py-3 text-xs">{r.status}</td>
                  <td className="px-4 py-3 text-xs">{r.sbom_verified ? "Verified" : "Pending"}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
