/** @page ForecastingPage — Multi-horizon time-series power demand and peak load forecasting. */
import React, { useEffect, useState } from "react";
import { Play, TrendingUp } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import ChartContainer from "../components/ChartContainer";
import DashboardLayout from "../components/DashboardLayout";
import DataTable from "../components/DataTable";
import LoadingState from "../components/LoadingState";
import MetricCard from "../components/MetricCard";
import { useAuth } from "../context/AuthContext";

export default function ForecastingPage() {
  const { hasPermission } = useAuth();
  const [storedForecasts, setStoredForecasts] = useState([]);
  const [liveResult, setLiveResult] = useState(null);
  const [algorithm, setAlgorithm] = useState("GRADIENT_BOOSTING");
  const [horizonDays, setHorizonDays] = useState(7);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const loadForecasts = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get("/forecasts/?page_size=60");
      setStoredForecasts(res.data.results || res.data || []);
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadForecasts();
  }, []);

  const runForecast = async () => {
    setBusy(true);
    setMsg("");
    setErr("");
    try {
      const res = await apiClient.post("/ml/forecast-demand/", {
        algorithm,
        horizon_days: Number(horizonDays),
      });
      setLiveResult(res.data);
      setMsg(
        `Generated ${res.data.horizon_days}-day forecast using ${res.data.algorithm} (MAE=${res.data.metrics.MAE}, RMSE=${res.data.metrics.RMSE}).`
      );
      loadForecasts();
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const chartSeries = liveResult?.forecast_series || storedForecasts;
  const peakDay =
    liveResult?.peak_demand_forecast ||
    (storedForecasts.length > 0
      ? storedForecasts.reduce((a, b) => (a.predicted_demand_kwh > b.predicted_demand_kwh ? a : b))
      : null);

  return (
    <DashboardLayout
      title="Power Demand Forecasting & Peak Load Analysis"
      subtitle="Time-series electricity demand prediction (Moving Average, Exponential Smoothing, SARIMA, Random Forest, Gradient Boosting)"
    >
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      {hasPermission("forecast.run") && (
        <div className="utility-panel p-4 flex flex-wrap items-end gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Forecasting Model</label>
            <select className="utility-input w-56" value={algorithm} onChange={(e) => setAlgorithm(e.target.value)}>
              <option value="GRADIENT_BOOSTING">Gradient Boosting Regressor</option>
              <option value="RANDOM_FOREST">Random Forest Regressor</option>
              <option value="SARIMA">SARIMA Time-Series</option>
              <option value="EXPONENTIAL_SMOOTHING">Exponential Smoothing (Holt-Winters)</option>
              <option value="MOVING_AVERAGE">Moving Average (Seasonal Factor)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Forecast Horizon</label>
            <select className="utility-input w-44" value={horizonDays} onChange={(e) => setHorizonDays(e.target.value)}>
              <option value={1}>Next Day (1 Day)</option>
              <option value={7}>Next 7 Days</option>
              <option value={14}>Next 14 Days</option>
              <option value={30}>Monthly (30 Days)</option>
            </select>
          </div>
          <button type="button" disabled={busy} onClick={runForecast} className="utility-btn-primary">
            <Play className="w-4 h-4" /> {busy ? "Forecasting..." : "Run Demand Forecast"}
          </button>
        </div>
      )}

      {liveResult?.frequency_note && <AlertPanel type="info" message={liveResult.frequency_note} />}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <MetricCard
          title="Peak Forecast Demand"
          value={peakDay ? peakDay.predicted_demand_kwh : "—"}
          unit="kWh"
          icon={TrendingUp}
          tone="navy"
          subtitle={peakDay ? `Peak Date: ${peakDay.forecast_date}` : ""}
        />
        <MetricCard
          title="Forecast Error (MAE / RMSE)"
          value={liveResult?.metrics ? `${liveResult.metrics.MAE} / ${liveResult.metrics.RMSE}` : "Persisted"}
          tone="blue"
          subtitle={liveResult?.metrics?.MAPE != null ? `MAPE: ${liveResult.metrics.MAPE}%` : "Holdout validation"}
        />
        <MetricCard
          title="Forecast Points Active"
          value={chartSeries.length}
          tone="teal"
          subtitle={`Algorithm: ${liveResult?.algorithm || storedForecasts[0]?.algorithm || "GRADIENT_BOOSTING"}`}
        />
      </div>

      {loading && !liveResult ? (
        <LoadingState />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <ChartContainer title="Projected Grid Demand Horizon" subtitle="Predicted kWh with confidence bounds">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartSeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="forecast_date" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Area type="monotone" dataKey="upper_bound_kwh" stroke="#93c5fd" fill="#dbeafe" name="Upper Bound" />
                <Area type="monotone" dataKey="predicted_demand_kwh" stroke="#0B2D52" fill="#0284C7" fillOpacity={0.25} name="Predicted kWh" />
                <Area type="monotone" dataKey="lower_bound_kwh" stroke="#cbd5e1" fill="#ffffff" name="Lower Bound" />
              </AreaChart>
            </ResponsiveContainer>
          </ChartContainer>

          {liveResult?.validation_comparison?.length > 0 ? (
            <ChartContainer title="Holdout Actual vs Predicted Demand" subtitle="Model backtest validation window">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={liveResult.validation_comparison}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="actual_kwh" stroke="#0B2D52" strokeWidth={2} name="Actual kWh" />
                  <Line type="monotone" dataKey="predicted_kwh" stroke="#D97706" strokeWidth={2} name="Predicted kWh" />
                </LineChart>
              </ResponsiveContainer>
            </ChartContainer>
          ) : (
            <ChartContainer title="Peak Demand Hours Profile" subtitle="Hourly demand distribution (when hourly timestamps exist)">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={liveResult?.peak_hours_summary || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="hour" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="avg_kwh" fill="#0F3A68" name="Avg Hourly kWh" />
                </BarChart>
              </ResponsiveContainer>
            </ChartContainer>
          )}
        </div>
      )}

      <DataTable
        data={chartSeries}
        columns={[
          { key: "forecast_date", label: "Forecast Date" },
          { key: "predicted_demand_kwh", label: "Predicted Demand (kWh)" },
          { key: "lower_bound_kwh", label: "Lower Bound (kWh)" },
          { key: "upper_bound_kwh", label: "Upper Bound (kWh)" },
          {
            key: "is_peak_period",
            label: "Peak Flag",
            render: (r) => (r.is_peak_period ? <span className="text-red-700 font-bold">Peak Load</span> : "Normal"),
          },
        ]}
      />
    </DashboardLayout>
  );
}
