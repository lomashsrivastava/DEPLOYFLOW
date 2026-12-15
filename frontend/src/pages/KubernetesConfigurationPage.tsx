import { FormEvent, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface ManifestValidationResult {
  valid: boolean;
  errors: string[];
  resources: Array<{ kind: string; name: string; namespace: string }>;
}

export function KubernetesConfigurationPage() {
  const { activeOrg } = useAuth();
  const [manifestYaml, setManifestYaml] = useState(
    `apiVersion: apps/v1\nkind: Deployment\nmetadata:\n  name: web\n  namespace: prod\nspec:\n  template:\n    spec:\n      containers:\n        - name: web\n          image: ghcr.io/acme/web@sha256:${"a".repeat(64)}\n          resources:\n            requests:\n              cpu: "100m"\n              memory: "128Mi"\n            limits:\n              cpu: "500m"\n              memory: "256Mi"`
  );
  const [allowedNamespaces, setAllowedNamespaces] = useState("default, prod");
  const [result, setResult] = useState<ManifestValidationResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleValidate = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeOrg) return;
    setError(null);
    try {
      const namespaces = allowedNamespaces.split(",").map((s) => s.trim()).filter(Boolean);
      const res = await apiRequest<ManifestValidationResult>(`/k8s/manifests/validate?org_id=${activeOrg.id}`, {
        method: "POST",
        body: JSON.stringify({ manifest_yaml: manifestYaml, allowed_namespaces: namespaces }),
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Validation request failed.");
    }
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Kubernetes Policy & Manifest Validator</h1>
        <p className="text-sm text-slate-600">Enforces non-privileged containers, resource limits, allowed namespaces, and digest-pinned images.</p>
      </div>

      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}

      <form onSubmit={handleValidate} className="space-y-3 rounded-xl border bg-white p-4">
        <div>
          <label className="block text-xs font-medium text-slate-600">Allowed Namespaces (comma-separated)</label>
          <input
            value={allowedNamespaces}
            onChange={(e) => setAllowedNamespaces(e.target.value)}
            className="mt-1 w-full rounded-lg border px-3 py-1.5 text-sm"
          />
        </div>
        <textarea
          rows={10}
          value={manifestYaml}
          onChange={(e) => setManifestYaml(e.target.value)}
          className="w-full rounded-lg border p-2 font-mono text-xs"
        />
        <button type="submit" className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white">
          Validate Manifest
        </button>
      </form>

      {result && (
        <div className={`rounded-xl border p-4 text-sm ${result.valid ? "border-emerald-200 bg-emerald-50" : "border-red-200 bg-red-50"}`}>
          <p className="font-semibold">{result.valid ? "Manifest Validated" : "Validation Failed"}</p>
          {result.errors.length > 0 && (
            <ul className="mt-2 list-disc pl-5 text-xs text-red-700">
              {result.errors.map((err, idx) => <li key={idx}>{err}</li>)}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
