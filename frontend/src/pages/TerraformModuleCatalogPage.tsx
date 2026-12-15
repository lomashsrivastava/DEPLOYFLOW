import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface TfModule {
  id: string;
  name: string;
  version: string;
  provider: string;
  description: string;
}

export function TerraformModuleCatalogPage() {
  const { activeOrg } = useAuth();
  const [modules, setModules] = useState<TfModule[]>([]);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setModules(await apiRequest<TfModule[]>(`/terraform/modules?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Approved Terraform Module Catalog</h1>
      <div className="grid gap-4 md:grid-cols-3">
        {modules.map((m) => (
          <div key={m.id} className="rounded-xl border bg-white p-4">
            <p className="font-semibold text-slate-900">{m.name}</p>
            <p className="text-xs text-slate-500">{m.provider} v{m.version}</p>
            <p className="mt-2 text-xs text-slate-600">{m.description}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
