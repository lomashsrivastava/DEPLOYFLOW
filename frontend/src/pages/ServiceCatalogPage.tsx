import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface CatalogService {
  id: string;
  name: string;
  description: string | null;
  team_owner: string;
  technical_owner: string;
  lifecycle_status: string;
  language: string;
  framework: string;
  criticality: string;
}

interface CatalogDependency {
  id: string;
  service_id: string;
  depends_on_service_id: string;
  dependency_type: string;
}

interface GoldenTemplate {
  template_id: string;
  name: string;
  version: string;
  language: string;
  framework: string;
  description: string;
}

export function ServiceCatalogPage() {
  const { activeOrg } = useAuth();
  const [services, setServices] = useState<CatalogService[]>([]);
  const [dependencies, setDependencies] = useState<CatalogDependency[]>([]);
  const [templates, setTemplates] = useState<GoldenTemplate[]>([]);
  const [search, setSearch] = useState("");
  const [lifecycleFilter, setLifecycleFilter] = useState("");
  const [name, setName] = useState("");
  const [teamOwner, setTeamOwner] = useState("platform-team");
  const [technicalOwner, setTechnicalOwner] = useState("lead-eng");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const orgId = activeOrg?.id;
  const loadSeqRef = useRef(0);

  const load = useCallback(async () => {
    if (!orgId) return;
    const seq = ++loadSeqRef.current;
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams({ org_id: orgId });
      if (search.trim()) qs.set("search", search.trim());
      if (lifecycleFilter) qs.set("lifecycle_status", lifecycleFilter);
      const [svc, deps, tmpls] = await Promise.all([
        apiRequest<CatalogService[]>(`/catalog/services?${qs.toString()}`),
        apiRequest<CatalogDependency[]>(`/catalog/dependencies?org_id=${orgId}`),
        apiRequest<GoldenTemplate[]>(`/catalog/templates?org_id=${orgId}`),
      ]);
      if (seq !== loadSeqRef.current) return;
      setServices(svc);
      setDependencies(deps);
      setTemplates(tmpls);
    } catch (err) {
      if (seq !== loadSeqRef.current) return;
      setError(err instanceof Error ? err.message : "Failed to load service catalog.");
    } finally {
      if (seq === loadSeqRef.current) {
        setLoading(false);
      }
    }
  }, [orgId, search, lifecycleFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeOrg || !name.trim()) return;
    setError(null);
    try {
      await apiRequest(`/catalog/services?org_id=${activeOrg.id}`, {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          team_owner: teamOwner.trim(),
          technical_owner: technicalOwner.trim(),
          language: "python",
          framework: "fastapi",
          lifecycle_status: "experimental",
          criticality: "tier2",
        }),
      });
      setName("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to register service.");
    }
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Internal Developer Platform — Service Catalog</h1>
        <p className="text-sm text-slate-600">Service ownership, dependency graph, and golden-path project templates.</p>
      </div>

      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}

      <form onSubmit={handleCreate} className="grid gap-3 rounded-xl border bg-white p-4 md:grid-cols-4">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Service name (e.g. billing-api)"
          className="rounded-lg border px-3 py-2 text-sm"
        />
        <input
          value={teamOwner}
          onChange={(e) => setTeamOwner(e.target.value)}
          placeholder="Team owner"
          className="rounded-lg border px-3 py-2 text-sm"
        />
        <input
          value={technicalOwner}
          onChange={(e) => setTechnicalOwner(e.target.value)}
          placeholder="Technical owner"
          className="rounded-lg border px-3 py-2 text-sm"
        />
        <button type="submit" className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white">
          Register Service
        </button>
      </form>

      <div className="flex flex-wrap gap-3">
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search services..."
          className="rounded-lg border bg-white px-3 py-2 text-sm"
        />
        <select
          value={lifecycleFilter}
          onChange={(e) => setLifecycleFilter(e.target.value)}
          className="rounded-lg border bg-white px-3 py-2 text-sm"
        >
          <option value="">All lifecycles</option>
          <option value="experimental">experimental</option>
          <option value="production">production</option>
          <option value="deprecated">deprecated</option>
        </select>
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading service catalog...</p>
      ) : services.length === 0 ? (
        <div className="rounded-xl border bg-white p-6 text-sm text-slate-500">No services registered yet.</div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {services.map((s) => (
            <div key={s.id} className="rounded-xl border bg-white p-4">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-slate-900">{s.name}</h2>
                <span className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-700">
                  {s.lifecycle_status} / {s.criticality}
                </span>
              </div>
              <p className="mt-1 text-xs text-slate-600">
                Team: {s.team_owner} | Tech: {s.technical_owner} | {s.language}/{s.framework}
              </p>
            </div>
          ))}
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-xl border bg-white p-4">
          <h2 className="font-semibold text-slate-900">Dependencies ({dependencies.length})</h2>
          <ul className="mt-2 space-y-1 text-xs text-slate-600">
            {dependencies.map((d) => (
              <li key={d.id}>
                {d.service_id} → {d.depends_on_service_id} ({d.dependency_type})
              </li>
            ))}
          </ul>
        </div>
        <div className="rounded-xl border bg-white p-4">
          <h2 className="font-semibold text-slate-900">Golden-Path Templates ({templates.length})</h2>
          <ul className="mt-2 space-y-1 text-xs text-slate-600">
            {templates.map((t) => (
              <li key={t.template_id}>
                {t.name} v{t.version} ({t.language}/{t.framework})
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
