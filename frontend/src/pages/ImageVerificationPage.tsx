import { FormEvent, useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { ImageSignatureEntry } from "../types";

export function ImageVerificationPage() {
  const { activeOrg } = useAuth();
  const [imageId, setImageId] = useState("");
  const [signerIdentity, setSignerIdentity] = useState("cosign-keyless-oidc");
  const [signature, setSignature] = useState<ImageSignatureEntry | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const checkSignature = useCallback(async () => {
    if (!activeOrg || !imageId.trim()) return;
    setMessage(null);
    const res = await apiRequest<ImageSignatureEntry | null>(
      `/security/images/${imageId.trim()}/verify?org_id=${activeOrg.id}`
    );
    setSignature(res);
    if (!res) setMessage("No verified signature found for this image.");
  }, [activeOrg, imageId]);

  useEffect(() => {
    setSignature(null);
  }, [activeOrg]);

  const handleSign = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeOrg || !imageId.trim()) return;
    const res = await apiRequest<ImageSignatureEntry>(
      `/security/images/${imageId.trim()}/sign?org_id=${activeOrg.id}`,
      {
        method: "POST",
        body: JSON.stringify({ signer_identity: signerIdentity.trim() }),
      }
    );
    setSignature(res);
    setMessage("Cosign signature & provenance metadata recorded.");
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Image Signing & Provenance Verification</h1>
        <p className="text-sm text-slate-600">Sign container image digests with Cosign metadata and verify provenance before release promotion.</p>
      </div>

      <form onSubmit={handleSign} className="flex flex-wrap items-end gap-3 rounded-xl border bg-white p-4">
        <div>
          <label className="block text-xs font-medium text-slate-600">Container Image ID</label>
          <input
            value={imageId}
            onChange={(e) => setImageId(e.target.value)}
            placeholder="UUID"
            className="mt-1 w-72 rounded-lg border px-3 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600">Signer Identity</label>
          <input
            value={signerIdentity}
            onChange={(e) => setSignerIdentity(e.target.value)}
            className="mt-1 rounded-lg border px-3 py-1.5 text-sm"
          />
        </div>
        <button type="submit" className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white">
          Sign Image
        </button>
        <button
          type="button"
          onClick={() => void checkSignature()}
          className="rounded-lg border px-4 py-2 text-sm font-medium"
        >
          Verify
        </button>
      </form>

      {message && <p className="text-sm text-slate-700">{message}</p>}

      {signature && (
        <div className="rounded-xl border bg-white p-4 space-y-1 text-sm">
          <p className="font-semibold text-emerald-700">Verified: {signature.verified ? "Yes" : "No"}</p>
          <p className="font-mono text-xs">Digest: {signature.image_digest}</p>
          <p className="text-xs text-slate-600">Signer: {signature.signer_identity}</p>
          <p className="text-xs text-slate-600">Provenance: {signature.provenance_summary}</p>
        </div>
      )}
    </div>
  );
}
