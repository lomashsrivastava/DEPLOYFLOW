import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { SecurityDashboardSummary } from "../types";

export function SecurityDashboardPage() {
  const { activeOrg } = useAuth();
  const [summary, setSummary] = useState<SecurityDashboardSummary | null>(null);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setSummary(await apiRequest<SecurityDashboardSummary>(`/security/dashboard?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">DevSecOps Security Overview</h1>
          <p className="text-sm text-slate-600">
            Trivy, Gitleaks, Semgrep, Checkov scans, Cosign image verification, policy gates, and exceptions.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/security/vulnerabilities" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">
            Vulnerabilities
          </Link>
          <Link to="/security/policies" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">
            Policies
          </Link>
          <Link to="/security/scans" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">
            Scan History
          </Link>
          <Link to="/security/images" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">
            Image Verification
          </Link>
          <Link to="/security/exceptions" className="rounded-lg border bg-white px-3 py-2 text-xs font-medium">
            Exceptions
          </Link>
        </div>
      </div>

      {summary ? (
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <div className="rounded-xl border bg-white p-4">
            <p className="text-xs text-slate-500">Total Scans</p>
            <p className="mt-1 text-2xl font-bold">{summary.total_scans}</p>
            <p className="text-xs text-slate-500">
              {summary.passed_scans} passed / {summary.failed_scans} failed
            </p>
          </div>
          <div className="rounded-xl border bg-white p-4">
            <p className="text-xs text-slate-500">Open Critical / High</p>
            <p className="mt-1 text-2xl font-bold text-red-600">
              {summary.open_critical} / {summary.open_high}
            </p>
          </div>
          <div className="rounded-xl border bg-white p-4">
            <p className="text-xs text-slate-500">Signed Images</p>
            <p className="mt-1 flex items-center gap-1.5 text-2xl font-bold text-emerald-700">
              <ShieldCheck className="h-5 w-5" />
              {summary.signed_images}
            </p>
          </div>
          <div className="rounded-xl border bg-white p-4">
            <p className="text-xs text-slate-500">Active Policies / Exceptions</p>
            <p className="mt-1 text-2xl font-bold">
              {summary.active_policies} / {summary.active_exceptions}
            </p>
          </div>
        </div>
      ) : (
        <div className="rounded-xl border bg-white p-8 text-center text-sm text-slate-500">
          <ShieldAlert className="mx-auto mb-2 h-6 w-6" /> Loading security summary...
        </div>
      )}
    </div>
  );
}
