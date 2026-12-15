import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface GovPolicy {
  id: string;
  name: string;
  enforcement_mode: string;
  adapter_mode: string;
  version: number;
}

interface VaultRef {
  id: string;
  name: string;
  vault_path: string;
  secret_version: number;
  status: string;
}

interface OIDCProvider {
  id: string;
  name: string;
  issuer_url: string;
  default_role: string;
}

export function GovernancePage() {
  const { activeOrg } = useAuth();
  const [policies, setPolicies] = useState<GovPolicy[]>([]);
  const [vaultRefs, setVaultRefs] = useState<VaultRef[]>([]);
  const [oidcProviders, setOidcProviders] = useState<OIDCProvider[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setError(null);
    try {
      const [p, v, o] = await Promise.all([
        apiRequest<GovPolicy[]>(`/governance/policies?org_id=${activeOrg.id}`),
        apiRequest<VaultRef[]>(`/governance/vault/references?org_id=${activeOrg.id}`),
        apiRequest<OIDCProvider[]>(`/governance/oidc/providers?org_id=${activeOrg.id}`),
      ]);
      setPolicies(p);
      setVaultRefs(v);
      setOidcProviders(o);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load governance data.");
    }
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Enterprise Governance (OPA, Vault & OIDC)</h1>
        <p className="text-sm text-slate-600">Policy-as-code enforcement, Vault KV v2 secret references, and OIDC identity configuration.</p>
      </div>
      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-xl border bg-white p-4">
          <h2 className="font-semibold text-slate-900">Policies ({policies.length})</h2>
          <ul className="mt-2 space-y-1 text-xs text-slate-600">
            {policies.map((p) => <li key={p.id}>{p.name} — {p.enforcement_mode} ({p.adapter_mode})</li>)}
          </ul>
        </div>
        <div className="rounded-xl border bg-white p-4">
          <h2 className="font-semibold text-slate-900">Vault References ({vaultRefs.length})</h2>
          <ul className="mt-2 space-y-1 text-xs text-slate-600">
            {vaultRefs.map((v) => <li key={v.id}>{v.name} (v{v.secret_version}, {v.status})</li>)}
          </ul>
        </div>
        <div className="rounded-xl border bg-white p-4">
          <h2 className="font-semibold text-slate-900">OIDC Providers ({oidcProviders.length})</h2>
          <ul className="mt-2 space-y-1 text-xs text-slate-600">
            {oidcProviders.map((o) => <li key={o.id}>{o.name} ({o.default_role})</li>)}
          </ul>
        </div>
      </div>
    </div>
  );
}
