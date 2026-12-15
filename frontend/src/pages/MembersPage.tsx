import { FormEvent, useCallback, useEffect, useState } from "react";
import { Trash2, UserPlus } from "lucide-react";
import { ApiError, apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { OrganizationMember } from "../types";

export function MembersPage() {
  const { activeOrg, user } = useAuth();
  const [members, setMembers] = useState<OrganizationMember[]>([]);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<"admin" | "developer" | "viewer">("developer");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const canManage = activeOrg?.role === "owner" || activeOrg?.role === "admin";

  const loadMembers = useCallback(async () => {
    if (!activeOrg) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiRequest<OrganizationMember[]>(`/organizations/${activeOrg.id}/members`);
      setMembers(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load members.");
    } finally {
      setLoading(false);
    }
  }, [activeOrg]);

  useEffect(() => {
    void loadMembers();
  }, [loadMembers]);

  const handleAdd = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeOrg) return;
    setError(null);
    try {
      await apiRequest<OrganizationMember>(`/organizations/${activeOrg.id}/members`, {
        method: "POST",
        body: JSON.stringify({ email: email.trim(), role }),
      });
      setEmail("");
      await loadMembers();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to add member.");
    }
  };

  const handleRoleChange = async (memberId: string, newRole: string) => {
    if (!activeOrg) return;
    setError(null);
    try {
      await apiRequest<OrganizationMember>(`/organizations/${activeOrg.id}/members/${memberId}`, {
        method: "PATCH",
        body: JSON.stringify({ role: newRole }),
      });
      await loadMembers();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update role.");
    }
  };

  const handleRemove = async (memberId: string) => {
    if (!activeOrg) return;
    setError(null);
    try {
      await apiRequest<void>(`/organizations/${activeOrg.id}/members/${memberId}`, {
        method: "DELETE",
      });
      await loadMembers();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to remove member.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">Organization Members</h2>
        <p className="text-sm text-slate-500">Role-based access control for {activeOrg?.name}</p>
      </div>

      {canManage && (
        <form onSubmit={handleAdd} className="bg-white rounded-xl border border-slate-200 p-5 flex flex-col sm:flex-row gap-3">
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Existing user email"
            className="flex-1 px-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
          <select
            value={role}
            onChange={(e) => setRole(e.target.value as "admin" | "developer" | "viewer")}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm"
          >
            <option value="viewer">Viewer</option>
            <option value="developer">Developer</option>
            <option value="admin">Admin</option>
          </select>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium"
          >
            <UserPlus className="w-4 h-4" />
            <span>Add Member</span>
          </button>
        </form>
      )}

      {error && (
        <div role="alert" className="p-3 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        {loading ? (
          <div className="p-6 text-sm text-slate-500">Loading members...</div>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-6 py-3">User</th>
                <th className="px-6 py-3">Email</th>
                <th className="px-6 py-3">Role</th>
                {canManage && <th className="px-6 py-3 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {members.map((m) => (
                <tr key={m.id}>
                  <td className="px-6 py-3.5 font-medium text-slate-900">{m.full_name}</td>
                  <td className="px-6 py-3.5 text-slate-600">{m.email}</td>
                  <td className="px-6 py-3.5">
                    {canManage && m.user_id !== user?.id && m.role !== "owner" ? (
                      <select
                        value={m.role}
                        onChange={(e) => handleRoleChange(m.id, e.target.value)}
                        className="px-2 py-1 rounded border border-slate-300 text-xs capitalize"
                      >
                        <option value="viewer">viewer</option>
                        <option value="developer">developer</option>
                        <option value="admin">admin</option>
                      </select>
                    ) : (
                      <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-xs capitalize">
                        {m.role}
                      </span>
                    )}
                  </td>
                  {canManage && (
                    <td className="px-6 py-3.5 text-right">
                      {m.user_id !== user?.id && m.role !== "owner" && (
                        <button
                          type="button"
                          onClick={() => handleRemove(m.id)}
                          className="text-red-600 hover:text-red-800 p-1"
                          aria-label={`Remove ${m.email}`}
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
