/** @page MLModelsPage — ML model training, version activation, metrics, and feature importance. */
import React, { useEffect, useState } from "react";
import { CheckCircle2, Play } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import ChartContainer from "../components/ChartContainer";
import DashboardLayout from "../components/DashboardLayout";
import DataTable from "../components/DataTable";
import LoadingState from "../components/LoadingState";
import { useAuth } from "../context/AuthContext";

export default function MLModelsPage() {
  const { hasPermission } = useAuth();
  const [versions, setVersions] = useState([]);
  const [algorithm, setAlgorithm] = useState("RANDOM_FOREST");
  const [selectedVersion, setSelectedVersion] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const loadVersions = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get("/ml/models/versions/");
      const list = res.data || [];
      setVersions(list);
      if (list.length > 0) {
        const withImp = list.find((v) => v.feature_importance?.length > 0) || list[0];
        setSelectedVersion(withImp);
      }
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadVersions();
  }, []);

  const trainBillModel = async () => {
    setBusy(true);
    setErr("");
    setMsg("");
    try {
      const res = await apiClient.post("/ml/train-bill-model/", { algorithm });
      setMsg(`Trained ${res.data.model_name} (${res.data.version_tag}) and promoted to production.`);
      setSelectedVersion(res.data);
      loadVersions();
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const activateVersion = async (versionId) => {
    try {
      await apiClient.post("/ml/models/activate_version/", { version_id: versionId });
      setMsg("Activated selected model version for production predictions.");
      loadVersions();
    } catch (e) {
      setErr(getApiErrorMessage(e));
    }
  };

  return (
    <DashboardLayout
      title="ML Model Training, Versioning & Evaluation"
      subtitle="Train regression models, compare evaluation metrics (MAE, RMSE, R², MAPE), and inspect feature importance"
    >
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      {hasPermission("ml.train") && (
        <div className="utility-panel p-4 flex flex-wrap items-end gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Bill Prediction Regression Algorithm</label>
            <select className="utility-input w-64" value={algorithm} onChange={(e) => setAlgorithm(e.target.value)}>
              <option value="RANDOM_FOREST">Random Forest Regressor</option>
              <option value="XGBOOST">XGBoost Regressor</option>
              <option value="LINEAR_REGRESSION">Linear Regression</option>
            </select>
          </div>
          <button type="button" disabled={busy} onClick={trainBillModel} className="utility-btn-primary">
            <Play className="w-4 h-4" /> {busy ? "Training Model..." : "Train & Evaluate Bill Model"}
          </button>
        </div>
      )}

      {selectedVersion?.feature_importance?.length > 0 && (
        <ChartContainer
          title={`Feature Importance — ${selectedVersion.model_name} (${selectedVersion.version_tag})`}
          subtitle="Relative contribution of engineered features to predicted monthly kWh"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={selectedVersion.feature_importance.slice(0, 10)} layout="vertical" margin={{ left: 90 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis type="number" tick={{ fontSize: 11 }} />
              <YAxis type="category" dataKey="feature" tick={{ fontSize: 11 }} width={120} />
              <Tooltip />
              <Bar dataKey="importance" fill="#0F3A68" name="Importance" />
            </BarChart>
          </ResponsiveContainer>
        </ChartContainer>
      )}

      {loading ? <LoadingState /> : (
        <DataTable
          data={versions}
          columns={[
            { key: "model_name", label: "Model Name" },
            { key: "task_type", label: "Task" },
            { key: "algorithm", label: "Algorithm" },
            { key: "version_tag", label: "Version" },
            { key: "training_sample_count", label: "Samples" },
            {
              key: "evaluations",
              label: "Metrics",
              sortable: false,
              render: (r) => (r.evaluations || []).map((e) => `${e.metric_name}=${e.metric_value}`).join(" | "),
            },
            {
              key: "is_production",
              label: "Status",
              render: (r) =>
                r.is_production ? (
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-teal-100 text-teal-800 text-[11px] font-bold">
                    <CheckCircle2 className="w-3 h-3" /> Active
                  </span>
                ) : (
                  <span className="text-slate-500">Archived</span>
                ),
            },
            {
              key: "actions",
              label: "Actions",
              sortable: false,
              render: (r) => (
                <div className="flex items-center gap-2">
                  {r.feature_importance?.length > 0 && (
                    <button type="button" onClick={() => setSelectedVersion(r)} className="text-[#0284C7] hover:underline">
                      Inspect
                    </button>
                  )}
                  {!r.is_production && hasPermission("ml.train") && (
                    <button type="button" onClick={() => activateVersion(r.id)} className="text-[#0F3A68] font-semibold hover:underline">
                      Activate
                    </button>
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
