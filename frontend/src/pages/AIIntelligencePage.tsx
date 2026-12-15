import { FormEvent, useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface AIAnalysis {
  id: string;
  analysis_type: string;
  provider: string;
  execution_mode: string;
  category: string | null;
  risk_score: number | null;
  confidence_pct: number;
  summary: string;
}

export function AIIntelligencePage() {
  const { activeOrg } = useAuth();
  const [analyses, setAnalyses] = useState<AIAnalysis[]>([]);
  const [logText, setLogText] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeOrg) return;
    setError(null);
    try {
      setAnalyses(await apiRequest<AIAnalysis[]>(`/ai/analyses?org_id=${activeOrg.id}`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load AI analyses.");
    }
  }, [activeOrg]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleAnalyze = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeOrg || !logText.trim()) return;
    setError(null);
    try {
      await apiRequest(`/ai/pipeline-failures/analyze?org_id=${activeOrg.id}`, {
        method: "POST",
        body: JSON.stringify({ log_text: logText }),
      });
      setLogText("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Analysis failed.");
    }
  };

  if (!activeOrg) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">AI DevOps Intelligence</h1>
        <p className="text-sm text-slate-600">Deterministic-first failure classification, deployment risk scoring, and redacted incident summaries.</p>
      </div>
      {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      <form onSubmit={handleAnalyze} className="space-y-3 rounded-xl border bg-white p-4">
        <textarea
          rows={4}
          value={logText}
          onChange={(e) => setLogText(e.target.value)}
          placeholder="Paste pipeline failure log..."
          className="w-full rounded-lg border p-2 font-mono text-xs"
        />
        <button type="submit" className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white">
          Analyze Failure Log
        </button>
      </form>
      <div className="space-y-3">
        {analyses.map((a) => (
          <div key={a.id} className="rounded-xl border bg-white p-4 text-sm">
            <p className="font-semibold text-slate-900">
              {a.analysis_type} ({a.category ?? "-"}) — Confidence {a.confidence_pct}% [{a.execution_mode}]
            </p>
            <p className="mt-1 text-xs text-slate-700">{a.summary}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
