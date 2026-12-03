/** @page RecommendationsPage — Data-driven energy-saving recommendations with estimated savings. */
import React, { useEffect, useState } from "react";
import { Check, Lightbulb, RefreshCw } from "lucide-react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";
import EmptyState from "../components/EmptyState";
import LoadingState from "../components/LoadingState";

export default function RecommendationsPage() {
  const [recs, setRecs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const loadRecs = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get("/recommendations/");
      setRecs(res.data.results || res.data || []);
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRecs();
  }, []);

  const refreshEngine = async () => {
    setBusy(true);
    setMsg("");
    setErr("");
    try {
      const res = await apiClient.post("/recommendations/refresh/", {});
      setMsg(`Generated ${res.data.recommendations_generated} data-driven energy recommendations.`);
      loadRecs();
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const acknowledge = async (id) => {
    try {
      await apiClient.post(`/recommendations/${id}/acknowledge/`);
      loadRecs();
    } catch (e) {
      setErr(getApiErrorMessage(e));
    }
  };

  return (
    <DashboardLayout
      title="Energy-Saving Recommendation Engine"
      subtitle="Data-driven efficiency recommendations based on consumption trends, peak-hour ratios, and category benchmarks"
      actions={
        <button type="button" disabled={busy} onClick={refreshEngine} className="utility-btn-primary">
          <RefreshCw className={`w-4 h-4 ${busy ? "animate-spin" : ""}`} /> Refresh Recommendations
        </button>
      }
    >
      <AlertPanel
        type="info"
        message="All savings figures displayed below are analytical estimates derived from historical usage patterns and are not guaranteed reductions."
      />
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      {loading ? (
        <LoadingState />
      ) : recs.length === 0 ? (
        <EmptyState title="No recommendations yet" description="Click Refresh Recommendations to analyze current usage patterns." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {recs.map((r) => (
            <div key={r.id} className="utility-panel p-4 flex flex-col justify-between gap-3">
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Lightbulb className="w-4 h-4 text-amber-600 shrink-0" />
                    <h3 className="text-sm font-bold text-[#0B2D52]">{r.title}</h3>
                  </div>
                  <span className={`text-[10px] font-bold px-2 py-0.5 rounded ${
                    r.priority === "HIGH" ? "bg-red-100 text-red-800" : r.priority === "MEDIUM" ? "bg-amber-100 text-amber-800" : "bg-slate-100 text-slate-700"
                  }`}>
                    {r.priority} PRIORITY
                  </span>
                </div>
                <p className="text-xs text-slate-700 leading-relaxed">{r.recommendation_text}</p>
                <div className="bg-slate-50 border border-slate-200 rounded p-2.5 text-[11px] text-slate-600">
                  <strong>Reason:</strong> {r.reason}
                </div>
              </div>

              <div className="border-t border-slate-200 pt-2.5 flex items-center justify-between gap-2 text-xs">
                <div>
                  <span className="font-bold text-teal-700">
                    Est. Potential Savings: ~{r.estimated_savings_kwh} kWh ({r.estimated_savings_pct}%)
                  </span>
                  <div className="text-[10px] text-slate-400">Period: {r.relevant_period} • {r.consumer_code}</div>
                </div>
                {!r.is_acknowledged ? (
                  <button type="button" onClick={() => acknowledge(r.id)} className="utility-btn-secondary py-1 px-2.5 text-xs">
                    <Check className="w-3.5 h-3.5" /> Acknowledge
                  </button>
                ) : (
                  <span className="text-[11px] font-semibold text-teal-700">Acknowledged</span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </DashboardLayout>
  );
}
