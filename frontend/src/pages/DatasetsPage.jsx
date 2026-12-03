/** @page DatasetsPage — CSV/Excel dataset upload, column mapping, preprocessing, and export UI. */
import React, { useEffect, useState } from "react";
import { CheckCircle2, Download, Play, Upload } from "lucide-react";
import apiClient, { API_BASE_URL, getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";
import DataTable from "../components/DataTable";
import FileUpload from "../components/FileUpload";
import LoadingState from "../components/LoadingState";
import { useAuth } from "../context/AuthContext";

export default function DatasetsPage() {
  const { hasPermission } = useAuth();
  const [datasets, setDatasets] = useState([]);
  const [orgs, setOrgs] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [orgId, setOrgId] = useState("");
  const [isDemo, setIsDemo] = useState(false);
  const [activePreview, setActivePreview] = useState(null);
  const [mapping, setMapping] = useState({});
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const loadDatasets = async () => {
    setLoading(true);
    try {
      const [dRes, oRes] = await Promise.all([
        apiClient.get("/datasets/"),
        apiClient.get("/organizations/").catch(() => ({ data: [] })),
      ]);
      setDatasets(dRes.data.results || dRes.data || []);
      const oList = oRes.data.results || oRes.data || [];
      setOrgs(oList);
      if (oList[0] && !orgId) setOrgId(String(oList[0].id));
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDatasets();
  }, []);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      setErr("Please choose a CSV or Excel dataset file first.");
      return;
    }
    setBusy(true);
    setErr("");
    setMsg("");
    try {
      const fd = new FormData();
      fd.append("file", selectedFile);
      if (orgId) fd.append("organization", orgId);
      fd.append("is_synthetic_demo", isDemo ? "true" : "false");
      const res = await apiClient.post("/datasets/", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setActivePreview(res.data);
      setMapping(res.data.validation?.effective_mapping || {});
      setMsg(`Uploaded "${selectedFile.name}" (${res.data.dataset.total_rows} rows). Review mapping and click Process & Load.`);
      setSelectedFile(null);
      loadDatasets();
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
    } finally {
      setBusy(false);
    }
  };

  const handleInspect = async (datasetId) => {
    setBusy(true);
    setErr("");
    try {
      const res = await apiClient.get(`/datasets/${datasetId}/preview/`);
      setActivePreview(res.data);
      setMapping(res.data.validation?.effective_mapping || {});
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
    } finally {
      setBusy(false);
    }
  };

  const handleProcess = async () => {
    if (!activePreview?.dataset?.id) return;
    setBusy(true);
    setErr("");
    setMsg("");
    try {
      const res = await apiClient.post(`/datasets/${activePreview.dataset.id}/process/`, {
        column_mapping: mapping,
        impute_missing: true,
      });
      setMsg(`Processed ${res.data.valid_rows} valid records into database (Imputed: ${res.data.imputed_rows}, Duplicates Removed: ${res.data.duplicate_rows}).`);
      setActivePreview((prev) => ({ ...prev, dataset: res.data }));
      loadDatasets();
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
    } finally {
      setBusy(false);
    }
  };

  const handleExport = async (datasetId, fmt) => {
    try {
      const res = await apiClient.get(`/datasets/${datasetId}/export/?file_format=${fmt}`, { responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement("a");
      a.href = url;
      a.download = `powerpulse_dataset_${datasetId}.${fmt}`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
    }
  };

  return (
    <DashboardLayout
      title="Electricity Dataset Upload & Preprocessing"
      subtitle="Ingest CSV/Excel files, configure column mappings, validate anomalies/missing data, and load into MySQL"
    >
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      {hasPermission("datasets.upload") && (
        <form onSubmit={handleUpload} className="utility-panel p-4 space-y-4">
          <div className="text-sm font-bold text-[#0B2D52]">Upload Electricity Consumption Dataset</div>
          <FileUpload selectedFile={selectedFile} onFileSelect={setSelectedFile} />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3">
              <select className="utility-input w-64" value={orgId} onChange={(e) => setOrgId(e.target.value)}>
                {orgs.map((o) => <option key={o.id} value={o.id}>{o.code} - {o.name}</option>)}
              </select>
              <label className="inline-flex items-center gap-2 text-xs text-slate-700">
                <input type="checkbox" checked={isDemo} onChange={(e) => setIsDemo(e.target.checked)} />
                Mark records as Synthetic / Demo data
              </label>
            </div>
            <button type="submit" disabled={busy || !selectedFile} className="utility-btn-primary">
              <Upload className="w-4 h-4" /> {busy ? "Uploading..." : "Upload & Inspect Dataset"}
            </button>
          </div>
        </form>
      )}

      {activePreview && (
        <div className="utility-panel p-4 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
            <div>
              <h3 className="text-sm font-bold text-[#0B2D52]">
                Schema Mapping &amp; Validation: {activePreview.dataset.file_name}
              </h3>
              <p className="text-xs text-slate-500">
                Rows: {activePreview.dataset.total_rows} | Duplicates: {activePreview.validation?.duplicate_rows} | Invalid Dates: {activePreview.validation?.invalid_date_rows} | Invalid kWh: {activePreview.validation?.invalid_consumption_rows}
              </p>
            </div>
            {hasPermission("datasets.upload") && activePreview.dataset.status !== "COMPLETED" && (
              <button type="button" disabled={busy} onClick={handleProcess} className="utility-btn-primary">
                <Play className="w-4 h-4" /> {busy ? "Processing..." : "Preprocess & Load into Database"}
              </button>
            )}
          </div>

          {/* Configurable Column Mapping */}
          <div>
            <div className="text-xs font-bold text-slate-700 mb-2">Configurable Column Mapping</div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
              {(activePreview.canonical_fields || []).map((cf) => (
                <div key={cf}>
                  <label className="block text-[10px] font-semibold uppercase text-slate-500 mb-0.5">{cf}</label>
                  <select
                    className="utility-input py-1 text-xs"
                    value={mapping[cf] || ""}
                    onChange={(e) => setMapping({ ...mapping, [cf]: e.target.value })}
                  >
                    <option value="">-- Unmapped --</option>
                    {(activePreview.dataset.detected_columns || []).map((col) => (
                      <option key={col} value={col}>{col}</option>
                    ))}
                  </select>
                </div>
              ))}
            </div>
          </div>

          {/* Preview Rows */}
          {activePreview.preview?.length > 0 && (
            <div className="overflow-x-auto border border-slate-200 rounded">
              <table className="min-w-full text-xs">
                <thead className="bg-slate-100">
                  <tr>
                    {Object.keys(activePreview.preview[0]).map((k) => (
                      <th key={k} className="px-2.5 py-1.5 text-left font-bold text-slate-700 whitespace-nowrap">{k}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {activePreview.preview.slice(0, 8).map((row, i) => (
                    <tr key={i}>
                      {Object.values(row).map((val, j) => (
                        <td key={j} className="px-2.5 py-1.5 whitespace-nowrap text-slate-600">{String(val ?? "—")}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {loading ? <LoadingState /> : (
        <DataTable
          data={datasets}
          columns={[
            { key: "file_name", label: "Dataset File" },
            { key: "file_format", label: "Format" },
            { key: "total_rows", label: "Raw Rows" },
            { key: "valid_rows", label: "Loaded Rows" },
            { key: "imputed_rows", label: "Imputed" },
            { key: "duplicate_rows", label: "Duplicates" },
            {
              key: "status",
              label: "Status",
              render: (r) => (
                <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-bold ${
                  r.status === "COMPLETED" ? "bg-teal-100 text-teal-800" : r.status === "FAILED" ? "bg-red-100 text-red-800" : "bg-amber-100 text-amber-800"
                }`}>
                  {r.status === "COMPLETED" && <CheckCircle2 className="w-3 h-3" />} {r.status}
                </span>
              ),
            },
            {
              key: "actions",
              label: "Actions",
              sortable: false,
              render: (r) => (
                <div className="flex items-center gap-2">
                  <button type="button" onClick={() => handleInspect(r.id)} className="text-[#0284C7] hover:underline font-medium">
                    Inspect
                  </button>
                  {r.status === "COMPLETED" && hasPermission("datasets.export") && (
                    <>
                      <button type="button" onClick={() => handleExport(r.id, "csv")} className="inline-flex items-center gap-0.5 text-slate-700 hover:underline">
                        <Download className="w-3 h-3" /> CSV
                      </button>
                      <button type="button" onClick={() => handleExport(r.id, "xlsx")} className="inline-flex items-center gap-0.5 text-slate-700 hover:underline">
                        <Download className="w-3 h-3" /> XLSX
                      </button>
                    </>
                  )}
                </div>
              ),
            },
          ]}
        />
      )}
    </DashboardLayout>
  );
}
