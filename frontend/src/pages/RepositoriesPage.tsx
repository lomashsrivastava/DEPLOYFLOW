import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  GitBranch,
  Lock,
  RefreshCw,
  Search,
  Trash2,
  Unlock,
  Webhook,
} from "lucide-react";
import { ApiError, apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type {
  GitHubIntegration,
  Repository,
  RepositoryListResponse,
  RepositorySyncResult,
  WebhookStatus,
} from "../types";

export function RepositoriesPage() {
  const { activeOrg } = useAuth();
  const [searchParams] = useSearchParams();

  const [integrations, setIntegrations] = useState<GitHubIntegration[]>([]);
  const [repos, setRepos] = useState<Repository[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const perPage = 10;

  const [search, setSearch] = useState("");
  const [visibility, setVisibility] = useState<"" | "public" | "private">("");
  const [selectedRepo, setSelectedRepo] = useState<Repository | null>(null);
  const [webhookStatus, setWebhookStatus] = useState<WebhookStatus | null>(null);

  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [confirmDisconnectId, setConfirmDisconnectId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const isAdmin = activeOrg?.role === "owner" || activeOrg?.role === "admin";
  const canSync = isAdmin || activeOrg?.role === "developer";

  useEffect(() => {
    const ghStatus = searchParams.get("github_status");
    const login = searchParams.get("login");
    const reason = searchParams.get("reason");
    if (ghStatus === "connected") {
      setBanner({ type: "success", text: `GitHub account ${login ?? ""} connected successfully.` });
    } else if (ghStatus === "error") {
      setBanner({ type: "error", text: reason || "GitHub connection failed." });
    }
  }, [searchParams]);

  const loadData = useCallback(async () => {
    if (!activeOrg) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({
        org_id: activeOrg.id,
        page: String(page),
        per_page: String(perPage),
      });
      if (search.trim()) params.set("search", search.trim());
      if (visibility) params.set("visibility", visibility);

      const [integData, repoData] = await Promise.all([
        apiRequest<GitHubIntegration[]>(`/integrations/github?org_id=${activeOrg.id}`),
        apiRequest<RepositoryListResponse>(`/repositories?${params.toString()}`),
      ]);
      setIntegrations(integData);
      setRepos(repoData.items);
      setTotal(repoData.total);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load repositories.");
    } finally {
      setLoading(false);
    }
  }, [activeOrg, page, search, visibility]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleConnectGitHub = async () => {
    if (!activeOrg) return;
    setConnecting(true);
    setError(null);
    try {
      const res = await apiRequest<{ authorization_url: string }>(
        `/integrations/github/connect?org_id=${activeOrg.id}`
      );
      window.location.assign(res.authorization_url);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to initiate GitHub OAuth.");
      setConnecting(false);
    }
  };

  const handleValidateIntegration = async (integrationId: string) => {
    if (!activeOrg) return;
    setError(null);
    try {
      await apiRequest<GitHubIntegration>(
        `/integrations/github/${integrationId}/validate?org_id=${activeOrg.id}`,
        { method: "POST" }
      );
      setBanner({ type: "success", text: "GitHub integration credentials validated." });
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Validation failed.");
    }
  };

  const handleDisconnect = async (integrationId: string) => {
    if (!activeOrg) return;
    setError(null);
    try {
      await apiRequest<void>(`/integrations/github/${integrationId}?org_id=${activeOrg.id}`, {
        method: "DELETE",
      });
      setConfirmDisconnectId(null);
      setBanner({ type: "success", text: "GitHub integration disconnected." });
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to disconnect GitHub.");
    }
  };

  const handleSyncAll = async () => {
    if (!activeOrg) return;
    setSyncing(true);
    setError(null);
    try {
      const res = await apiRequest<RepositorySyncResult>(
        `/repositories/sync?org_id=${activeOrg.id}`,
        { method: "POST" }
      );
      setBanner({
        type: "success",
        text: `Synced ${res.synced_count} repositories (${res.created_count} added, ${res.updated_count} updated).`,
      });
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Repository synchronization failed.");
    } finally {
      setSyncing(false);
    }
  };

  const openRepoDetails = async (repo: Repository) => {
    if (!activeOrg) return;
    setSelectedRepo(repo);
    try {
      const wh = await apiRequest<WebhookStatus>(
        `/repositories/${repo.id}/webhook?org_id=${activeOrg.id}`
      );
      setWebhookStatus(wh);
    } catch {
      setWebhookStatus(null);
    }
  };

  const handleRegisterWebhook = async (repoId: string) => {
    if (!activeOrg) return;
    setError(null);
    try {
      const wh = await apiRequest<WebhookStatus>(
        `/repositories/${repoId}/webhook?org_id=${activeOrg.id}`,
        { method: "POST", body: JSON.stringify({}) }
      );
      setWebhookStatus(wh);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Webhook registration failed.");
    }
  };

  const handleDeleteWebhook = async (repoId: string) => {
    if (!activeOrg) return;
    setError(null);
    try {
      const wh = await apiRequest<WebhookStatus>(
        `/repositories/${repoId}/webhook?org_id=${activeOrg.id}`,
        { method: "DELETE" }
      );
      setWebhookStatus(wh);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to remove webhook.");
    }
  };

  const activeIntegration = integrations.find((i) => i.status === "connected") ?? integrations[0] ?? null;
  const totalPages = Math.max(1, Math.ceil(total / perPage));

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Repositories & GitHub</h2>
          <p className="text-sm text-slate-500">Connect GitHub via OAuth, sync repositories, and manage webhooks</p>
        </div>
        <div className="flex items-center gap-2">
          {isAdmin && (
            <button
              type="button"
              onClick={handleConnectGitHub}
              disabled={connecting}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-sm font-medium disabled:opacity-60"
            >
              <GitBranch className="w-4 h-4" />
              <span>{connecting ? "Redirecting..." : "Connect GitHub"}</span>
            </button>
          )}
          {canSync && (
            <button
              type="button"
              onClick={handleSyncAll}
              disabled={syncing || !activeIntegration || activeIntegration.status !== "connected"}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium disabled:opacity-50"
            >
              <RefreshCw className={`w-4 h-4 ${syncing ? "animate-spin" : ""}`} />
              <span>{syncing ? "Syncing..." : "Sync Repositories"}</span>
            </button>
          )}
        </div>
      </div>

      {banner && (
        <div
          role="status"
          className={`p-3.5 rounded-lg border flex items-center gap-2 text-sm ${
            banner.type === "success"
              ? "bg-emerald-50 border-emerald-200 text-emerald-800"
              : "bg-red-50 border-red-200 text-red-700"
          }`}
        >
          {banner.type === "success" ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <AlertCircle className="w-4 h-4 shrink-0" />}
          <span>{banner.text}</span>
        </div>
      )}

      {error && (
        <div role="alert" className="p-3.5 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* GitHub Integration Card */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-slate-900 mb-3">GitHub Integration Status</h3>
        {!activeIntegration ? (
          <p className="text-sm text-slate-500">
            No GitHub account connected for this organization yet.
          </p>
        ) : (
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-slate-900">@{activeIntegration.github_account_login}</span>
                <span
                  className={`text-xs px-2 py-0.5 rounded font-medium capitalize ${
                    activeIntegration.status === "connected"
                      ? "bg-emerald-100 text-emerald-800"
                      : "bg-amber-100 text-amber-800"
                  }`}
                >
                  {activeIntegration.status}
                </span>
              </div>
              <p className="text-xs text-slate-500">
                Scopes: <span className="font-mono">{activeIntegration.token_scopes ?? "—"}</span>
                {" · "}
                Last validated:{" "}
                {activeIntegration.last_validated_at
                  ? new Date(activeIntegration.last_validated_at).toLocaleString()
                  : "Never"}
              </p>
              {activeIntegration.last_error && (
                <p className="text-xs text-red-600">{activeIntegration.last_error}</p>
              )}
            </div>
            {isAdmin && activeIntegration.status !== "disconnected" && (
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => handleValidateIntegration(activeIntegration.id)}
                  className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium hover:bg-slate-50"
                >
                  Validate Token
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmDisconnectId(activeIntegration.id)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-red-200 text-red-600 text-xs font-medium hover:bg-red-50"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  <span>Disconnect</span>
                </button>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Disconnect Confirmation Dialog */}
      {confirmDisconnectId && (
        <div role="dialog" aria-modal="true" className="bg-amber-50 border border-amber-300 rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="text-sm text-amber-900">
            Disconnect this GitHub integration? Stored credentials will be revoked, while historical repository records are preserved.
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setConfirmDisconnectId(null)}
              className="px-3 py-1.5 rounded-lg bg-white border border-slate-300 text-xs font-medium"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={() => handleDisconnect(confirmDisconnectId)}
              className="px-3 py-1.5 rounded-lg bg-red-600 text-white text-xs font-medium"
            >
              Confirm Disconnect
            </button>
          </div>
        </div>
      )}

      {/* Search & Filters */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            placeholder="Search repositories by name, language, or description..."
            className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 bg-white text-sm"
          />
        </div>
        <select
          aria-label="Visibility filter"
          value={visibility}
          onChange={(e) => {
            setPage(1);
            setVisibility(e.target.value as "" | "public" | "private");
          }}
          className="px-3 py-2 rounded-lg border border-slate-300 bg-white text-sm"
        >
          <option value="">All visibility</option>
          <option value="public">Public</option>
          <option value="private">Private</option>
        </select>
      </div>

      {/* Repository Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        {loading ? (
          <div className="p-6 text-sm text-slate-500">Loading repositories...</div>
        ) : repos.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            No repositories found. Connect GitHub and click &ldquo;Sync Repositories&rdquo; to discover repositories.
          </div>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Repository</th>
                <th className="px-5 py-3">Visibility</th>
                <th className="px-5 py-3">Branch</th>
                <th className="px-5 py-3">Language</th>
                <th className="px-5 py-3">Sync</th>
                <th className="px-5 py-3">Webhook</th>
                <th className="px-5 py-3 text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {repos.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50">
                  <td className="px-5 py-3.5">
                    <div className="font-medium text-slate-900 flex items-center gap-2">
                      <span>{r.full_name}</span>
                      {r.is_archived && (
                        <span className="text-[11px] px-1.5 py-0.5 rounded bg-amber-100 text-amber-800">
                          Archived
                        </span>
                      )}
                    </div>
                    {r.description && <p className="text-xs text-slate-500 truncate max-w-xs">{r.description}</p>}
                  </td>
                  <td className="px-5 py-3.5 text-xs text-slate-600">
                    <span className="inline-flex items-center gap-1">
                      {r.is_private ? <Lock className="w-3.5 h-3.5" /> : <Unlock className="w-3.5 h-3.5" />}
                      {r.is_private ? "Private" : "Public"}
                    </span>
                  </td>
                  <td className="px-5 py-3.5 font-mono text-xs text-slate-700">{r.default_branch}</td>
                  <td className="px-5 py-3.5 text-xs text-slate-600">{r.language ?? "—"}</td>
                  <td className="px-5 py-3.5 text-xs">
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 capitalize">
                      {r.sync_status}
                    </span>
                  </td>
                  <td className="px-5 py-3.5 text-xs">
                    <span
                      className={`px-2 py-0.5 rounded capitalize ${
                        r.webhook_status === "registered"
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-slate-100 text-slate-700"
                      }`}
                    >
                      {r.webhook_status}
                    </span>
                  </td>
                  <td className="px-5 py-3.5 text-right">
                    <button
                      type="button"
                      onClick={() => openRepoDetails(r)}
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

      {/* Pagination */}
      {total > perPage && (
        <div className="flex items-center justify-between text-xs text-slate-600">
          <span>
            Page {page} of {totalPages} ({total} repositories)
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="px-3 py-1 rounded border border-slate-300 disabled:opacity-50"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="px-3 py-1 rounded border border-slate-300 disabled:opacity-50"
            >
              Next
            </button>
          </div>
        </div>
      )}

      {/* Repository Details & Webhook Panel */}
      {selectedRepo && (
        <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
          <div className="flex items-start justify-between">
            <div>
              <h3 className="text-lg font-semibold text-slate-900 flex items-center gap-2">
                <span>{selectedRepo.full_name}</span>
                {selectedRepo.html_url && (
                  <a
                    href={selectedRepo.html_url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-slate-400 hover:text-blue-600"
                  >
                    <ExternalLink className="w-4 h-4" />
                  </a>
                )}
              </h3>
              <p className="text-xs text-slate-500">
                GitHub ID: {selectedRepo.github_repo_id} · Last pushed:{" "}
                {selectedRepo.pushed_at ? new Date(selectedRepo.pushed_at).toLocaleString() : "—"}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setSelectedRepo(null)}
              className="text-xs text-slate-500 hover:text-slate-800"
            >
              Close
            </button>
          </div>

          <div className="border-t border-slate-100 pt-4">
            <h4 className="text-sm font-semibold text-slate-800 flex items-center gap-1.5 mb-2">
              <Webhook className="w-4 h-4 text-blue-600" />
              <span>Webhook Management</span>
            </h4>
            {webhookStatus ? (
              <div className="space-y-2 text-xs text-slate-600">
                <p>
                  Status: <strong className="capitalize">{webhookStatus.webhook_status}</strong>
                  {webhookStatus.webhook_id ? ` (Hook ID: ${webhookStatus.webhook_id})` : ""}
                </p>
                <p>
                  Last delivery:{" "}
                  {webhookStatus.last_delivery_at
                    ? `${new Date(webhookStatus.last_delivery_at).toLocaleString()} (${webhookStatus.last_delivery_status})`
                    : "No deliveries received yet"}
                </p>
                {webhookStatus.webhook_error && (
                  <p className="text-red-600">{webhookStatus.webhook_error}</p>
                )}
                {webhookStatus.manual_setup_instructions && (
                  <p className="text-amber-700 bg-amber-50 p-2 rounded border border-amber-200">
                    {webhookStatus.manual_setup_instructions}
                  </p>
                )}
                {isAdmin && (
                  <div className="flex gap-2 pt-2">
                    <button
                      type="button"
                      onClick={() => handleRegisterWebhook(selectedRepo.id)}
                      className="px-3 py-1.5 rounded-lg bg-blue-600 text-white font-medium"
                    >
                      Register / Reconcile Webhook
                    </button>
                    {webhookStatus.webhook_status === "registered" && (
                      <button
                        type="button"
                        onClick={() => handleDeleteWebhook(selectedRepo.id)}
                        className="px-3 py-1.5 rounded-lg border border-red-200 text-red-600 font-medium"
                      >
                        Disable Webhook
                      </button>
                    )}
                  </div>
                )}
              </div>
            ) : (
              <p className="text-xs text-slate-500">Loading webhook status...</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
