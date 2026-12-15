import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { SecurityScanEntry } from "../types";

export function ScanHistoryPage() {
  const { activeOrg } = useAuth();
  const [scans, setScans] = useState<SecurityScanEntry[]>([]);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setScans(await apiRequest<SecurityScanEntry[]>(`/security/scans?org_id=${activeOrg.id}`));
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Security Scan History</h1>
        <p className="text-sm text-slate-600">Audit trail of Trivy, Gitleaks, Semgrep, and Checkov executions.</p>
      </div>

      <div className="overflow-x-auto rounded-xl border bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Scanner</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Crit / High / Med / Low</th>
              <th className="px-4 py-3">Timestamp</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {scans.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-slate-500">
                  No security scans recorded yet.
                </td>
              </tr>
            ) : (
              scans.map((s) => (
                <tr key={s.id}>
                  <td className="px-4 py-3 font-medium">{s.scanner}</td>
                  <td className="px-4 py-3 text-xs">{s.scan_type}</td>
                  <td className="px-4 py-3 text-xs font-semibold">{s.status}</td>
                  <td className="px-4 py-3 text-xs">
                    {s.critical_count} / {s.high_count} / {s.medium_count} / {s.low_count}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-500">{new Date(s.created_at).toLocaleString()}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
