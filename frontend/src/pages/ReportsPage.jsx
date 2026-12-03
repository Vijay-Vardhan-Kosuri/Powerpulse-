/** @page ReportsPage — Multi-format (CSV, Excel, PDF) utility report export center. */
import React, { useState } from "react";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";

const REPORT_TYPES = [
  { id: "monthly_consumption", title: "Monthly Electricity Consumption Report", desc: "Aggregated monthly kWh consumption, averages, and active consumer counts." },
  { id: "consumer_consumption", title: "Consumer-wise Consumption Report", desc: "Total and daily average consumption across consumers in your authorized scope." },
  { id: "area_consumption", title: "Area-wise Consumption Report", desc: "Service area and district electricity demand distribution." },
  { id: "bill_predictions", title: "Monthly Bill & Prediction Report", desc: "Itemized official bills and estimated ML bill predictions." },
  { id: "anomaly_detection", title: "Anomaly Detection Report", desc: "Flagged consumption deviations, risk classifications, and verification statuses." },
  { id: "demand_forecasting", title: "Power Demand Forecasting Report", desc: "Projected future electricity demand series with prediction intervals." },
  { id: "ml_performance", title: "Machine Learning Performance Report", desc: "Model versions, training sample counts, MAE, RMSE, R², MAPE, and Silhouette scores." },
  { id: "energy_recommendations", title: "Energy-Saving Recommendations Report", desc: "Generated energy efficiency advisories and estimated potential savings." },
];

export default function ReportsPage() {
  const [downloading, setDownloading] = useState("");
  const [err, setErr] = useState("");

  const downloadReport = async (reportType, format) => {
    setDownloading(`${reportType}-${format}`);
    setErr("");
    try {
      const res = await apiClient.get(
        `/reports/export/?report_type=${reportType}&file_format=${format}`,
        { responseType: "blob" }
      );
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement("a");
      link.href = url;
      link.download = `powerpulse_${reportType}.${format}`;
      link.click();
      window.URL.revokeObjectURL(url);
    } catch (e) {
      setErr(getApiErrorMessage(e, "Report export failed or not permitted for your role."));
    } finally {
      setDownloading("");
    }
  };

  return (
    <DashboardLayout
      title="Reports & Multi-Format Data Export"
      subtitle="Generate and download official CSV, Excel (.xlsx), and PDF utility reports from live database records"
    >
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {REPORT_TYPES.map((rep) => (
          <div key={rep.id} className="utility-panel p-4 flex flex-col justify-between gap-3">
            <div>
              <h3 className="text-sm font-bold text-[#0B2D52]">{rep.title}</h3>
              <p className="text-xs text-slate-600 mt-1">{rep.desc}</p>
            </div>
            <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-200">
              {["csv", "xlsx", "pdf"].map((fmt) => {
                const busy = downloading === `${rep.id}-${fmt}`;
                return (
                  <button
                    key={fmt}
                    type="button"
                    disabled={Boolean(downloading)}
                    onClick={() => downloadReport(rep.id, fmt)}
                    className="utility-btn-secondary py-1.5 px-3 text-xs uppercase"
                  >
                    {fmt === "xlsx" ? <FileSpreadsheet className="w-3.5 h-3.5 text-teal-700" /> : fmt === "pdf" ? <FileText className="w-3.5 h-3.5 text-red-700" /> : <Download className="w-3.5 h-3.5 text-[#0F3A68]" />}
                    {busy ? "Generating..." : `Export ${fmt}`}
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </DashboardLayout>
  );
}
