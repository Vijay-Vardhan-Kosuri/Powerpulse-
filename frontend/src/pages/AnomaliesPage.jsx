/** @page AnomaliesPage — Abnormal consumption detection runner and verification workflow. */
import React, { useEffect, useState } from "react";
import { Play, ShieldAlert } from "lucide-react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";
import DataTable from "../components/DataTable";
import FilterPanel from "../components/FilterPanel";
import LoadingState from "../components/LoadingState";
import { useAuth } from "../context/AuthContext";

const RISK_STYLE = {
  CRITICAL: "bg-red-100 text-red-900 border-red-300",
  HIGH: "bg-orange-100 text-orange-900 border-orange-300",
  MEDIUM: "bg-amber-100 text-amber-900 border-amber-300",
  LOW: "bg-slate-100 text-slate-800 border-slate-300",
};

export default function AnomaliesPage() {
  const { hasPermission } = useAuth();
  const [anomalies, setAnomalies] = useState([]);
  const [method, setMethod] = useState("ISOLATION_FOREST");
  const [contamination, setContamination] = useState(0.05);
  const [riskFilter, setRiskFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [selected, setSelected] = useState(null);
  const [invStatus, setInvStatus] = useState("UNDER_REVIEW");
  const [invNotes, setInvNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const loadAnomalies = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get("/anomalies/?page_size=200");
      setAnomalies(res.data.results || res.data || []);
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAnomalies();
  }, []);

  const runDetection = async () => {
    setBusy(true);
    setMsg("");
    setErr("");
    try {
      const res = await apiClient.post("/ml/detect-anomalies/", {
        method,
        contamination: Number(contamination),
      });
      setMsg(
        `Analyzed ${res.data.total_records_analyzed} records via ${res.data.method}. Flagged ${res.data.anomalies_detected} anomalies (${res.data.newly_saved_anomalies} newly recorded).`
      );
      loadAnomalies();
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const submitInvestigation = async (e) => {
    e.preventDefault();
    if (!selected) return;
    setErr("");
    setMsg("");
    try {
      await apiClient.post(`/anomalies/${selected.id}/investigate/`, {
        investigation_status: invStatus,
        notes: invNotes,
      });
      setMsg(`Updated investigation status for ${selected.consumer_code} to ${invStatus}.`);
      setSelected(null);
      loadAnomalies();
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
    }
  };

  const filtered = anomalies.filter((a) => {
    if (riskFilter && a.risk_level !== riskFilter) return false;
    if (statusFilter && a.investigation_status !== statusFilter) return false;
    return true;
  });

  return (
    <DashboardLayout
      title="Abnormal Electricity Consumption Detection"
      subtitle="ML-based detection of consumption spikes, drop-offs, and irregular meter patterns requiring verification"
    >
      <AlertPanel
        type="info"
        title="Verification Policy"
        message="Flagged anomalies represent statistical/ML deviations requiring field or billing verification; anomalies are not automatically classified as electricity theft."
      />
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      {(hasPermission("anomalies.run") || hasPermission("ml.train")) && (
        <div className="utility-panel p-4 flex flex-wrap items-end gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Detection Algorithm</label>
            <select className="utility-input w-56" value={method} onChange={(e) => setMethod(e.target.value)}>
              <option value="ISOLATION_FOREST">Isolation Forest</option>
              <option value="LOCAL_OUTLIER_FACTOR">Local Outlier Factor (LOF)</option>
              <option value="STATISTICAL_ZSCORE">Statistical Z-Score Threshold</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Sensitivity (Contamination)</label>
            <input type="number" step="0.01" min="0.01" max="0.20" className="utility-input w-36" value={contamination} onChange={(e) => setContamination(e.target.value)} />
          </div>
          <button type="button" disabled={busy} onClick={runDetection} className="utility-btn-primary">
            <Play className="w-4 h-4" /> {busy ? "Scanning Records..." : "Run Anomaly Detection"}
          </button>
        </div>
      )}

      {selected && (
        <form onSubmit={submitInvestigation} className="utility-panel p-4 space-y-3 border-l-4 border-l-amber-600">
          <div className="flex items-center gap-2 text-sm font-bold text-[#0B2D52]">
            <ShieldAlert className="w-4 h-4 text-amber-600" />
            Investigate Anomaly: {selected.consumer_code} ({selected.detection_date})
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Investigation Status</label>
              <select className="utility-input" value={invStatus} onChange={(e) => setInvStatus(e.target.value)}>
                <option value="UNDER_REVIEW">Under Review</option>
                <option value="INSPECTION_SCHEDULED">Schedule Field Inspection</option>
                <option value="VERIFIED_NORMAL">Verified Normal</option>
                <option value="METER_FAULT_CONFIRMED">Meter Fault Confirmed</option>
                <option value="ESCALATED">Escalate to DISCOM</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Verification Notes</label>
              <input className="utility-input" required value={invNotes} onChange={(e) => setInvNotes(e.target.value)} placeholder="Enter inspection/billing remarks..." />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setSelected(null)} className="utility-btn-secondary">Cancel</button>
            <button type="submit" className="utility-btn-primary">Save Investigation Update</button>
          </div>
        </form>
      )}

      <FilterPanel onReset={() => { setRiskFilter(""); setStatusFilter(""); }}>
        <div>
          <label className="block text-[11px] font-semibold text-slate-600 mb-1">Risk Classification</label>
          <select className="utility-input" value={riskFilter} onChange={(e) => setRiskFilter(e.target.value)}>
            <option value="">All Risk Levels</option>
            <option value="CRITICAL">Critical</option>
            <option value="HIGH">High</option>
            <option value="MEDIUM">Medium</option>
            <option value="LOW">Low</option>
          </select>
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-600 mb-1">Investigation Status</label>
          <select className="utility-input" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="OPEN">Open</option>
            <option value="UNDER_REVIEW">Under Review</option>
            <option value="INSPECTION_SCHEDULED">Inspection Scheduled</option>
            <option value="VERIFIED_NORMAL">Verified Normal</option>
            <option value="METER_FAULT_CONFIRMED">Meter Fault Confirmed</option>
            <option value="ESCALATED">Escalated</option>
          </select>
        </div>
      </FilterPanel>

      {loading ? <LoadingState /> : (
        <DataTable
          data={filtered}
          columns={[
            { key: "consumer_code", label: "Consumer ID" },
            { key: "meter_code", label: "Meter ID" },
            { key: "detection_date", label: "Date" },
            { key: "recorded_kwh", label: "Recorded (kWh)" },
            { key: "expected_kwh", label: "Expected (kWh)" },
            {
              key: "deviation_pct",
              label: "Deviation %",
              render: (r) => `${r.deviation_pct > 0 ? "+" : ""}${r.deviation_pct}%`,
            },
            { key: "anomaly_score", label: "Score" },
            {
              key: "risk_level",
              label: "Risk",
              render: (r) => (
                <span className={`px-2 py-0.5 rounded border text-[10px] font-bold ${RISK_STYLE[r.risk_level] || ""}`}>
                  {r.risk_level}
                </span>
              ),
            },
            { key: "investigation_status", label: "Status" },
            ...(hasPermission("anomalies.investigate")
              ? [
                  {
                    key: "actions",
                    label: "Action",
                    sortable: false,
                    render: (r) => (
                      <button
                        type="button"
                        onClick={() => {
                          setSelected(r);
                          setInvStatus(r.investigation_status === "OPEN" ? "UNDER_REVIEW" : r.investigation_status);
                          setInvNotes(r.notes || "");
                        }}
                        className="text-[#0284C7] hover:underline font-semibold"
                      >
                        Investigate
                      </button>
                    ),
                  },
                ]
              : []),
          ]}
        />
      )}
    </DashboardLayout>
  );
}
