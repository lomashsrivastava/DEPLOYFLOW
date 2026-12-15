import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface ReleaseDetail {
  id: string;
  version_tag: string;
  image_digest: string;
  canonical_image_ref: string | null;
  status: string;
  release_notes: string | null;
}

export function ReleaseDetailsPage() {
  const { releaseId } = useParams<{ releaseId: string }>();
  const { activeOrg } = useAuth();
  const [release, setRelease] = useState<ReleaseDetail | null>(null);

  const load = useCallback(async () => {
    if (!activeOrg || !releaseId) return;
    setRelease(await apiRequest<ReleaseDetail>(`/releases/${releaseId}?org_id=${activeOrg.id}`));
  }, [activeOrg, releaseId]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">Release Details</h1>
      {release ? (
        <div className="rounded-xl border bg-white p-4 space-y-2 text-sm">
          <p className="font-semibold">Version: {release.version_tag}</p>
          <p className="font-mono text-xs">Digest: {release.image_digest}</p>
          <p className="text-xs text-slate-600">Status: {release.status}</p>
          <p className="text-xs text-slate-600">{release.release_notes ?? "No release notes."}</p>
        </div>
      ) : (
        <p className="text-sm text-slate-500">Loading release...</p>
      )}
    </div>
  );
}

