/** @page EdaClusteringPage — Exploratory data analysis diagnostics and K-Means household clustering. */
import React, { useEffect, useState } from "react";
import { Play } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import ChartContainer from "../components/ChartContainer";
import DashboardLayout from "../components/DashboardLayout";
import DataTable from "../components/DataTable";
import LoadingState from "../components/LoadingState";
import MetricCard from "../components/MetricCard";

export function EdaPage() {
  const [eda, setEda] = useState(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  useEffect(() => {
    apiClient
      .get("/ml/eda/")
      .then((res) => setEda(res.data))
      .catch((e) => setErr(getApiErrorMessage(e)))
      .finally(() => setLoading(false));
  }, []);

  const stats = eda?.summary_stats || {};

  return (
    <DashboardLayout title="Exploratory Data Analysis & Feature Insights" subtitle="Statistical distributions, outlier diagnostics, and feature correlations">
      {err && <AlertPanel type="error" message={err} />}
      {loading ? <LoadingState /> : eda?.insufficient_data ? (
        <AlertPanel type="warning" message={eda.message} />
      ) : (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <MetricCard title="Records Analyzed" value={(stats.record_count ?? 0).toLocaleString()} tone="navy" />
            <MetricCard title="Mean / Median kWh" value={`${stats.mean_kwh} / ${stats.median_kwh}`} tone="blue" />
            <MetricCard title="Std Dev / 95th Pct" value={`${stats.std_kwh} / ${stats.p95_kwh}`} tone="teal" />
            <MetricCard title="IQR Outliers" value={stats.iqr_outlier_count ?? 0} tone="amber" />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <ChartContainer title="Consumption Distribution Histogram" subtitle="Frequency buckets across kWh ranges">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={eda?.histogram || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="range" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#0F3A68" name="Record Count" />
                </BarChart>
              </ResponsiveContainer>
            </ChartContainer>

            <ChartContainer title="Average Usage by Category" subtitle="Mean kWh per consumer segment">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={eda?.category_summary || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="avg_kwh" fill="#0284C7" name="Mean kWh" />
                </BarChart>
              </ResponsiveContainer>
            </ChartContainer>
          </div>

          {eda?.correlation_matrix && Object.keys(eda.correlation_matrix).length > 0 && (
            <div className="utility-panel p-4 overflow-x-auto">
              <h3 className="text-sm font-bold text-[#0B2D52] mb-2">Numeric Feature Correlation Matrix</h3>
              <table className="min-w-full text-xs border border-slate-200">
                <thead className="bg-slate-100">
                  <tr>
                    <th className="p-2 text-left">Feature</th>
                    {Object.keys(eda.correlation_matrix).map((col) => (
                      <th key={col} className="p-2 text-right">{col}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {Object.entries(eda.correlation_matrix).map(([rowKey, cols]) => (
                    <tr key={rowKey}>
                      <td className="p-2 font-semibold">{rowKey}</td>
                      {Object.values(cols).map((v, i) => (
                        <td key={i} className="p-2 text-right font-mono">{Number(v).toFixed(3)}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </DashboardLayout>
  );
}

export function ClusteringPage() {
  const [clusters, setClusters] = useState([]);
  const [clusterSummary, setClusterSummary] = useState(null);
  const [nClusters, setNClusters] = useState(4);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const loadClusters = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get("/ml/clusters/");
      setClusters(res.data || []);
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadClusters();
  }, []);

  const runClustering = async () => {
    setBusy(true);
    setErr("");
    setMsg("");
    try {
      const res = await apiClient.post("/ml/cluster-households/", { n_clusters: Number(nClusters) });
      setClusterSummary(res.data);
      setMsg(`K-Means clustered ${res.data.consumer_count} households into ${res.data.n_clusters} groups (Silhouette: ${res.data.silhouette_score}).`);
      loadClusters();
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <DashboardLayout
      title="K-Means Household Consumption Clustering"
      subtitle="Segment households based on observed daily usage, variability, peak share, and seasonal swing"
    >
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      <div className="utility-panel p-4 flex flex-wrap items-end gap-4">
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Number of Clusters (k)</label>
          <select className="utility-input w-40" value={nClusters} onChange={(e) => setNClusters(e.target.value)}>
            {[2, 3, 4, 5, 6].map((k) => <option key={k} value={k}>{k} Clusters</option>)}
          </select>
        </div>
        <button type="button" disabled={busy} onClick={runClustering} className="utility-btn-primary">
          <Play className="w-4 h-4" /> {busy ? "Running K-Means..." : "Run K-Means Clustering"}
        </button>
      </div>

      {clusterSummary?.clusters && (
        <DataTable
          data={clusterSummary.clusters}
          columns={[
            { key: "cluster_id", label: "Cluster ID" },
            { key: "cluster_label", label: "Data-Driven Characterization" },
            { key: "consumer_count", label: "Households" },
            { key: "centroid_avg_daily_kwh", label: "Centroid Avg kWh/Day" },
            { key: "centroid_std_kwh", label: "Centroid Std Dev" },
            { key: "centroid_seasonal_range", label: "Seasonal Swing" },
          ]}
        />
      )}

      {loading ? <LoadingState /> : (
        <>
          <ChartContainer title="Household Clusters: Avg Daily kWh vs Variability" subtitle="Each point represents an electricity consumer">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis type="number" dataKey="avg_daily_kwh" name="Avg Daily kWh" />
                <YAxis type="number" dataKey="variance_score" name="Variability (CV)" />
                <ZAxis type="number" dataKey="seasonal_index" range={[50, 220]} name="Seasonal Range" />
                <Tooltip cursor={{ strokeDasharray: "3 3" }} />
                <Scatter name="Consumers" data={clusters} fill="#0F3A68" />
              </ScatterChart>
            </ResponsiveContainer>
          </ChartContainer>

          <DataTable
            data={clusters}
            columns={[
              { key: "consumer_code", label: "Consumer ID" },
              { key: "consumer_name", label: "Name" },
              { key: "consumer_category", label: "Category" },
              { key: "cluster_label", label: "Assigned Cluster" },
              { key: "avg_daily_kwh", label: "Avg Daily kWh" },
              { key: "peak_ratio", label: "Peak Ratio" },
              { key: "variance_score", label: "Variance CV" },
            ]}
          />
        </>
      )}
    </DashboardLayout>
  );
}
