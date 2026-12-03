/** @page InspectionsPage — Field inspector meter verification reports and DISCOM escalation. */
import React, { useEffect, useState } from "react";
import { ClipboardCheck } from "lucide-react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";
import DataTable from "../components/DataTable";
import LoadingState from "../components/LoadingState";
import { useAuth } from "../context/AuthContext";

export default function InspectionsPage() {
  const { hasPermission } = useAuth();
  const [reports, setReports] = useState([]);
  const [activeReport, setActiveReport] = useState(null);
  const [form, setForm] = useState({
    meter_condition: "NORMAL",
    observed_reading_kwh: "",
    status: "COMPLETED",
    findings: "",
    remarks: "",
    escalated_to_discom: false,
  });
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const loadReports = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get("/inspections/?page_size=100");
      setReports(res.data.results || res.data || []);
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReports();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!activeReport) return;
    setErr("");
    setMsg("");
    try {
      await apiClient.post(`/inspections/${activeReport.id}/submit_report/`, {
        ...form,
        observed_reading_kwh: form.observed_reading_kwh !== "" ? Number(form.observed_reading_kwh) : null,
      });
      setMsg(`Submitted inspection report for ${activeReport.consumer_code}.`);
      setActiveReport(null);
      loadReports();
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
    }
  };

  return (
    <DashboardLayout
      title="Field Meter Inspection Management & History"
      subtitle="Verify abnormal consumption alerts, record physical meter condition, and escalate suspicious cases"
    >
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      {activeReport && (
        <form onSubmit={handleSubmit} className="utility-panel p-4 space-y-3 border-l-4 border-l-[#0284C7]">
          <div className="flex items-center gap-2 text-sm font-bold text-[#0B2D52]">
            <ClipboardCheck className="w-4 h-4 text-[#0284C7]" />
            Submit Inspection Report: {activeReport.consumer_code} ({activeReport.meter_code})
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Physical Meter Condition</label>
              <select className="utility-input" value={form.meter_condition} onChange={(e) => setForm({ ...form, meter_condition: e.target.value })}>
                <option value="NORMAL">Normal</option>
                <option value="TAMPERED_SUSPECTED">Suspected Irregularity / Verification Needed</option>
                <option value="DISPLAY_FAULT">Display Fault</option>
                <option value="SEAL_BROKEN">Seal Damaged</option>
                <option value="BURNT_OR_DAMAGED">Burnt or Damaged</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Observed Meter Reading (kWh)</label>
              <input type="number" step="0.1" className="utility-input" value={form.observed_reading_kwh} onChange={(e) => setForm({ ...form, observed_reading_kwh: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Inspection Status</label>
              <select className="utility-input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                <option value="IN_PROGRESS">In Progress</option>
                <option value="COMPLETED">Completed</option>
                <option value="ESCALATED">Escalated</option>
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 mb-1">Field Findings *</label>
              <input required className="utility-input" value={form.findings} onChange={(e) => setForm({ ...form, findings: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Inspector Remarks</label>
              <input className="utility-input" value={form.remarks} onChange={(e) => setForm({ ...form, remarks: e.target.value })} />
            </div>
          </div>
          <label className="inline-flex items-center gap-2 text-xs font-semibold text-red-700">
            <input type="checkbox" checked={form.escalated_to_discom} onChange={(e) => setForm({ ...form, escalated_to_discom: e.target.checked })} />
            Escalate case to DISCOM Administration
          </label>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setActiveReport(null)} className="utility-btn-secondary">Cancel</button>
            <button type="submit" className="utility-btn-primary">Submit Inspection Report</button>
          </div>
        </form>
      )}

      {loading ? <LoadingState /> : (
        <DataTable
          data={reports}
          columns={[
            { key: "consumer_code", label: "Consumer ID" },
            { key: "meter_code", label: "Meter ID" },
            { key: "service_area_name", label: "Service Area" },
            { key: "inspector_username", label: "Inspector" },
            { key: "scheduled_date", label: "Scheduled" },
            { key: "meter_condition", label: "Meter Condition" },
            { key: "status", label: "Status" },
            {
              key: "escalated_to_discom",
              label: "Escalated",
              render: (r) => (r.escalated_to_discom ? <span className="text-red-700 font-bold">Yes</span> : "No"),
            },
            ...(hasPermission("inspections.submit")
              ? [
                  {
                    key: "actions",
                    label: "Action",
                    sortable: false,
                    render: (r) => (
                      <button
                        type="button"
                        onClick={() => {
                          setActiveReport(r);
                          setForm({
                            meter_condition: r.meter_condition || "NORMAL",
                            observed_reading_kwh: r.observed_reading_kwh ?? "",
                            status: r.status === "ASSIGNED" ? "COMPLETED" : r.status,
                            findings: r.findings || "",
                            remarks: r.remarks || "",
                            escalated_to_discom: r.escalated_to_discom || false,
                          });
                        }}
                        className="text-[#0284C7] hover:underline font-semibold"
                      >
                        Update / Submit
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
