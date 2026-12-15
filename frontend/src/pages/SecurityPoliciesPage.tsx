import { FormEvent, useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { SecurityPolicyEntry } from "../types";

export function SecurityPoliciesPage() {
  const { activeOrg } = useAuth();
  const [policies, setPolicies] = useState<SecurityPolicyEntry[]>([]);
  const [name, setName] = useState("");
  const [blockCritical, setBlockCritical] = useState(true);
  const [requireSigned, setRequireSigned] = useState(true);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setPolicies(await apiRequest<SecurityPolicyEntry[]>(`/security/policies?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeOrg || !name.trim()) return;
    await apiRequest(`/security/policies?org_id=${activeOrg.id}`, {
      method: "POST",
      body: JSON.stringify({
        name: name.trim(),
        block_critical_vulns: blockCritical,
        max_high_vulns: 5,
        require_secret_scan: true,
        require_signed_image: requireSigned,
      }),
    });
    setName("");
    await load();
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Security Policies & Gates</h1>
        <p className="text-sm text-slate-600">Enforce vulnerability thresholds, secret-leak blocks, and Cosign signature requirements.</p>
      </div>

      <form onSubmit={handleCreate} className="flex flex-wrap items-end gap-3 rounded-xl border bg-white p-4">
        <div>
          <label className="block text-xs font-medium text-slate-600">Policy Name</label>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="production-strict"
            className="mt-1 rounded-lg border px-3 py-1.5 text-sm"
          />
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={blockCritical} onChange={(e) => setBlockCritical(e.target.checked)} />
          Block Critical CVEs
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={requireSigned} onChange={(e) => setRequireSigned(e.target.checked)} />
          Require Signed Images
        </label>
        <button type="submit" className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white">
          Create Policy
        </button>
      </form>

      <div className="grid gap-4 md:grid-cols-2">
        {policies.map((p) => (
          <div key={p.id} className="rounded-xl border bg-white p-4">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-slate-900">{p.name}</h2>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium">
                {p.is_enabled ? "Enabled" : "Disabled"}
              </span>
            </div>
            <p className="mt-2 text-xs text-slate-600">
              Block Critical: {p.block_critical_vulns ? "Yes" : "No"} | Max High: {p.max_high_vulns} | Signed Required:{" "}
              {p.require_signed_image ? "Yes" : "No"}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
