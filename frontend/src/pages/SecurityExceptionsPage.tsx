import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { SecurityExceptionEntry } from "../types";

export function SecurityExceptionsPage() {
  const { activeOrg } = useAuth();
  const [exceptions, setExceptions] = useState<SecurityExceptionEntry[]>([]);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setExceptions(await apiRequest<SecurityExceptionEntry[]>(`/security/exceptions?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Security Policy Exceptions</h1>
        <p className="text-sm text-slate-600">Time-bounded, audited policy waivers with automatic expiration.</p>
      </div>

      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Scope</th>
              <th className="px-4 py-3">Reason</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Expires</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {exceptions.length === 0 ? (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-slate-500">
                  No active security policy exceptions.
                </td>
              </tr>
            ) : (
              exceptions.map((ex) => (
                <tr key={ex.id}>
                  <td className="px-4 py-3 font-mono text-xs">
                    {ex.scope_type}: {ex.scope_id}
                  </td>
                  <td className="px-4 py-3 text-xs">{ex.reason}</td>
                  <td className="px-4 py-3 text-xs font-semibold">{ex.status}</td>
                  <td className="px-4 py-3 text-xs text-slate-500">{new Date(ex.expires_at).toLocaleString()}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
