import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  Box,
  CheckCircle2,
  Copy,
  FileCode2,
  Plus,
  ShieldAlert,
  Terminal,
} from "lucide-react";
import { ApiError, apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type {
  ContainerImage,
  GhcrStatus,
  Repository,
  RepositoryListResponse,
} from "../types";

export function ImagesPage() {
  const { activeOrg } = useAuth();
  const [images, setImages] = useState<ContainerImage[]>([]);
  const [repos, setRepos] = useState<Repository[]>([]);
  const [ghcr, setGhcr] = useState<GhcrStatus | null>(null);
  const [selectedImage, setSelectedImage] = useState<ContainerImage | null>(null);
  const [buildLogs, setBuildLogs] = useState<string | null>(null);
  const [sbomJson, setSbomJson] = useState<Record<string, unknown> | null>(null);
  const [scanSummary, setScanSummary] = useState<{ vulnerability_status: string; scans: unknown[] } | null>(null);

  const [showCreate, setShowCreate] = useState(false);
  const [repoId, setRepoId] = useState("");
  const [commitSha, setCommitSha] = useState("");
  const [imageName, setImageName] = useState("");
  const [dockerfilePath, setDockerfilePath] = useState("Dockerfile");
  const [contextPath] = useState(".");
  const [platform, setPlatform] = useState("linux/amd64");
  const [sbomFormat, setSbomFormat] = useState<"spdx-json" | "cyclonedx-json">("spdx-json");

  const [dockerfileText, setDockerfileText] = useState("FROM python:3.12-slim\nWORKDIR /app\n");
  const [dfValidation, setDfValidation] = useState<{ valid: boolean; errors: string[]; warnings: string[] } | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const isAdmin = activeOrg?.role === "owner" || activeOrg?.role === "admin";
  const canBuild = isAdmin || activeOrg?.role === "developer";

  const loadAll = useCallback(async () => {
    if (!activeOrg) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [imgList, rList, ghcrStatus] = await Promise.all([
        apiRequest<ContainerImage[]>(`/images?org_id=${activeOrg.id}`),
        apiRequest<RepositoryListResponse>(`/repositories?org_id=${activeOrg.id}&per_page=100`),
        apiRequest<GhcrStatus>(`/registries/ghcr?org_id=${activeOrg.id}`),
      ]);
      setImages(imgList);
      setRepos(rList.items);
      setGhcr(ghcrStatus);
      if (rList.items.length > 0) {
        setRepoId((prev) => prev || rList.items[0].id);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load container images.");
    } finally {
      setLoading(false);
    }
  }, [activeOrg]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleValidateGhcr = async () => {
    if (!activeOrg) return;
    setError(null);
    try {
      const res = await apiRequest<GhcrStatus>(`/registries/ghcr/validate?org_id=${activeOrg.id}`, {
        method: "POST",
      });
      setGhcr(res);
      setBanner(res.message);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "GHCR validation failed.");
    }
  };

  const handleValidateDockerfile = async () => {
    if (!activeOrg || !repoId) return;
    setError(null);
    try {
      const res = await apiRequest<{ valid: boolean; errors: string[]; warnings: string[] }>(
        `/repositories/${repoId}/dockerfile/validate?org_id=${activeOrg.id}`,
        {
          method: "POST",
          body: JSON.stringify({
            dockerfile_path: dockerfilePath,
            context_path: contextPath,
            dockerfile_content: dockerfileText,
            platform,
          }),
        }
      );
      setDfValidation(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Dockerfile validation failed.");
    }
  };

  const handleQueueBuild = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeOrg) return;
    setError(null);
    try {
      const created = await apiRequest<ContainerImage>(`/builds?org_id=${activeOrg.id}`, {
        method: "POST",
        body: JSON.stringify({
          repository_id: repoId,
          commit_sha: commitSha.trim(),
          image_name: imageName.trim(),
          dockerfile_path: dockerfilePath.trim(),
          context_path: contextPath.trim(),
          platform,
          sbom_format: sbomFormat,
          generate_sbom: true,
          execute_now: false,
        }),
      });
      setShowCreate(false);
      setBanner(`Build queued with immutable tag ${created.tag}.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to queue build.");
    }
  };

  const inspectImage = async (img: ContainerImage) => {
    if (!activeOrg) return;
    setSelectedImage(img);
    setBuildLogs(null);
    setSbomJson(null);
    setScanSummary(null);
    try {
      const [logsRes, sbomRes, scanRes] = await Promise.all([
        apiRequest<{ logs: string }>(`/builds/${img.id}/logs?org_id=${activeOrg.id}`),
        apiRequest<{ sbom_json: Record<string, unknown> | null }>(`/images/${img.id}/sbom?org_id=${activeOrg.id}`),
        apiRequest<{ vulnerability_status: string; scans: unknown[] }>(`/images/${img.id}/scan?org_id=${activeOrg.id}`),
      ]);
      setBuildLogs(logsRes.logs);
      setSbomJson(sbomRes.sbom_json);
      setScanSummary(scanRes);
    } catch {
      // keep drawer open
    }
  };

  const copyCanonicalRef = async (ref: string) => {
    try {
      await navigator.clipboard.writeText(ref);
      setBanner(`Copied canonical reference: ${ref}`);
    } catch {
      setBanner(`Canonical reference: ${ref}`);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Docker Builds & Container Images</h2>
          <p className="text-sm text-slate-500">Immutable SHA tagging, GHCR digests, and SBOM artifacts</p>
        </div>
        {canBuild && (
          <button
            type="button"
            onClick={() => setShowCreate((v) => !v)}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium"
          >
            <Plus className="w-4 h-4" />
            <span>{showCreate ? "Close Build Form" : "New Image Build"}</span>
          </button>
        )}
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">GHCR Registry ({ghcr?.registry ?? "ghcr.io"})</h3>
          <p className="text-xs text-slate-500">{ghcr?.message ?? "Checking registry configuration..."}</p>
        </div>
        {isAdmin && (
          <button
            type="button"
            onClick={handleValidateGhcr}
            className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium hover:bg-slate-50"
          >
            Validate GHCR
          </button>
        )}
      </div>

      {banner && (
        <div role="status" className="p-3.5 rounded-lg bg-emerald-50 border border-emerald-200 text-sm text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{banner}</span>
        </div>
      )}

      {error && (
        <div role="alert" className="p-3.5 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {showCreate && (
        <form onSubmit={handleQueueBuild} className="bg-white rounded-xl border border-slate-200 p-6 space-y-4">
          <h3 className="text-base font-semibold text-slate-900">Configure Container Build</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label htmlFor="bld-repo" className="block text-xs font-medium text-slate-700 mb-1">Repository</label>
              <select
                id="bld-repo"
                required
                value={repoId}
                onChange={(e) => setRepoId(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
              >
                {repos.length === 0 && <option value="">No repositories</option>}
                {repos.map((r) => (
                  <option key={r.id} value={r.id}>{r.full_name}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="bld-img" className="block text-xs font-medium text-slate-700 mb-1">Image Name (owner/app)</label>
              <input
                id="bld-img"
                required
                value={imageName}
                onChange={(e) => setImageName(e.target.value)}
                placeholder="acme/api-service"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label htmlFor="bld-sha" className="block text-xs font-medium text-slate-700 mb-1">Full 40-char Commit SHA</label>
              <input
                id="bld-sha"
                required
                minLength={40}
                maxLength={40}
                value={commitSha}
                onChange={(e) => setCommitSha(e.target.value)}
                placeholder="0123456789abcdef0123456789abcdef01234567"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs font-mono"
              />
            </div>
            <div>
              <label htmlFor="bld-df" className="block text-xs font-medium text-slate-700 mb-1">Dockerfile Path</label>
              <input
                id="bld-df"
                required
                value={dockerfilePath}
                onChange={(e) => setDockerfilePath(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label htmlFor="bld-plat" className="block text-xs font-medium text-slate-700 mb-1">Platform</label>
              <select
                id="bld-plat"
                value={platform}
                onChange={(e) => setPlatform(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
              >
                <option value="linux/amd64">linux/amd64</option>
                <option value="linux/arm64">linux/arm64</option>
              </select>
            </div>
            <div>
              <label htmlFor="bld-sbom" className="block text-xs font-medium text-slate-700 mb-1">SBOM Format</label>
              <select
                id="bld-sbom"
                value={sbomFormat}
                onChange={(e) => setSbomFormat(e.target.value as "spdx-json" | "cyclonedx-json")}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
              >
                <option value="spdx-json">SPDX JSON</option>
                <option value="cyclonedx-json">CycloneDX JSON</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Dockerfile Validation Preview</label>
            <textarea
              rows={3}
              value={dockerfileText}
              onChange={(e) => setDockerfileText(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs font-mono"
            />
            {dfValidation && (
              <div className={`mt-2 p-2.5 rounded text-xs ${dfValidation.valid ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-700"}`}>
                {dfValidation.valid ? "Dockerfile is valid." : dfValidation.errors.join(" ")}
                {dfValidation.warnings.length > 0 && ` Warnings: ${dfValidation.warnings.join(" ")}`}
              </div>
            )}
          </div>

          <div className="flex gap-3">
            <button
              type="button"
              onClick={handleValidateDockerfile}
              disabled={!repoId}
              className="px-4 py-2 rounded-lg border border-slate-300 text-sm font-medium"
            >
              Validate Dockerfile
            </button>
            <button
              type="submit"
              disabled={!repoId}
              className="px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium disabled:opacity-50"
            >
              Queue Build
            </button>
          </div>
        </form>
      )}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        {loading ? (
          <div className="p-6 text-sm text-slate-500">Loading container images...</div>
        ) : images.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-500">
            <Box className="w-8 h-8 mx-auto text-slate-400 mb-2" />
            No container images built yet.
          </div>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Image</th>
                <th className="px-5 py-3">Immutable Tag</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Digest</th>
                <th className="px-5 py-3">SBOM</th>
                <th className="px-5 py-3 text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {images.map((img) => (
                <tr key={img.id} className="hover:bg-slate-50">
                  <td className="px-5 py-3.5 font-medium text-slate-900">{img.image_name}</td>
                  <td className="px-5 py-3.5 font-mono text-xs text-slate-700">{img.tag.slice(0, 18)}...</td>
                  <td className="px-5 py-3.5 text-xs">
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-800 capitalize">{img.build_status}</span>
                  </td>
                  <td className="px-5 py-3.5 font-mono text-xs text-slate-600">
                    {img.digest_verified ? "Verified" : "Local/Pending"}
                  </td>
                  <td className="px-5 py-3.5 text-xs">{img.sbom_format ?? "—"}</td>
                  <td className="px-5 py-3.5 text-right">
                    <button
                      type="button"
                      onClick={() => inspectImage(img)}
                      className="text-blue-600 hover:underline text-xs font-medium"
                    >
                      Inspect
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {selectedImage && (
        <div className="bg-white rounded-xl border border-slate-200 p-6 space-y-4">
          <div className="flex items-start justify-between">
            <div>
              <h3 className="text-lg font-semibold text-slate-900">{selectedImage.image_name}</h3>
              <p className="text-xs font-mono text-slate-500">SHA: {selectedImage.commit_sha}</p>
              {selectedImage.canonical_ref && (
                <div className="mt-2 flex items-center gap-2 text-xs font-mono bg-slate-100 px-2.5 py-1.5 rounded">
                  <span>{selectedImage.canonical_ref}</span>
                  <button
                    type="button"
                    onClick={() => copyCanonicalRef(selectedImage.canonical_ref!)}
                    className="text-blue-600 hover:text-blue-800"
                    aria-label="Copy canonical reference"
                  >
                    <Copy className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}
            </div>
            <button type="button" onClick={() => setSelectedImage(null)} className="text-xs text-slate-500">
              Close
            </button>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 text-xs">
            <div className="border border-slate-200 rounded-lg p-3">
              <div className="font-semibold text-slate-800 flex items-center gap-1.5 mb-2">
                <Terminal className="w-4 h-4 text-blue-600" />
                <span>Build Logs</span>
              </div>
              <pre className="font-mono whitespace-pre-wrap text-slate-600 max-h-40 overflow-y-auto">
                {buildLogs || "No build logs recorded."}
              </pre>
            </div>
            <div className="border border-slate-200 rounded-lg p-3">
              <div className="font-semibold text-slate-800 flex items-center gap-1.5 mb-2">
                <FileCode2 className="w-4 h-4 text-emerald-600" />
                <span>SBOM ({selectedImage.sbom_format ?? "None"})</span>
              </div>
              <pre className="font-mono whitespace-pre-wrap text-slate-600 max-h-40 overflow-y-auto">
                {sbomJson ? JSON.stringify(sbomJson, null, 2).slice(0, 600) : "No SBOM generated."}
              </pre>
            </div>
            <div className="border border-slate-200 rounded-lg p-3">
              <div className="font-semibold text-slate-800 flex items-center gap-1.5 mb-2">
                <ShieldAlert className="w-4 h-4 text-amber-600" />
                <span>Vulnerability Summary</span>
              </div>
              <p className="text-slate-600 capitalize">
                Status: <strong>{scanSummary?.vulnerability_status ?? selectedImage.vulnerability_status}</strong>
              </p>
              <p className="text-slate-500 mt-1">
                Scans recorded: {scanSummary?.scans.length ?? 0}
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
