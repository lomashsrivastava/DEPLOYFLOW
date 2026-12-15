import { FormEvent, useState } from "react";
import { Building2, Plus } from "lucide-react";
import { ApiError, apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { Organization } from "../types";

export function OrganizationsPage() {
  const { organizations, activeOrg, setActiveOrgId, refreshProfile } = useAuth();
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (name.trim().length < 2) {
      setError("Organization name must be at least 2 characters.");
      return;
    }
    setCreating(true);
    try {
      const created = await apiRequest<Organization>("/organizations", {
        method: "POST",
        body: JSON.stringify({ name: name.trim() }),
      });
      setName("");
      await refreshProfile();
      setActiveOrgId(created.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create organization.");
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">Organizations</h2>
        <p className="text-sm text-slate-500">Manage multi-tenant workspaces and switch active context</p>
      </div>

      <form onSubmit={handleCreate} className="bg-white rounded-xl border border-slate-200 p-5 flex flex-col sm:flex-row gap-3">
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="New organization name (e.g., Platform Engineering)"
          className="flex-1 px-3 py-2 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          required
        />
        <button
          type="submit"
          disabled={creating}
          className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium"
        >
          <Plus className="w-4 h-4" />
          <span>{creating ? "Creating..." : "Create Organization"}</span>
        </button>
      </form>

      {error && (
        <div role="alert" className="p-3 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {organizations.map((org) => {
          const isActive = activeOrg?.id === org.id;
          return (
            <div
              key={org.id}
              className={`bg-white rounded-xl border p-5 shadow-sm ${
                isActive ? "border-blue-500 ring-1 ring-blue-500" : "border-slate-200"
              }`}
            >
              <div className="flex items-start justify-between mb-3">
                <div className="flex items-center gap-2">
                  <Building2 className="w-5 h-5 text-blue-600" />
                  <h3 className="font-semibold text-slate-900">{org.name}</h3>
                </div>
                <span className="text-xs font-medium px-2 py-0.5 rounded bg-slate-100 text-slate-700 capitalize">
                  {org.role}
                </span>
              </div>
              <p className="text-xs font-mono text-slate-500 mb-4">{org.slug}</p>
              <button
                type="button"
                onClick={() => setActiveOrgId(org.id)}
                disabled={isActive}
                className="w-full py-1.5 px-3 rounded-lg text-xs font-medium border border-slate-200 hover:bg-slate-50 disabled:bg-blue-50 disabled:text-blue-700 disabled:border-blue-200"
              >
                {isActive ? "Active Workspace" : "Switch to Workspace"}
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}
