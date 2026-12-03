/** @page ComparisonPage — Staff multi-household comparison and consumer privacy-safe benchmarks. */
import React, { useEffect, useState } from "react";
import {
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

export default function ComparisonPage() {
  const [data, setData] = useState(null);
  const [selectedIds, setSelectedIds] = useState([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  const fetchComparison = async (ids = []) => {
    setLoading(true);
    try {
      const q = ids.length ? `?consumer_ids=${ids.join(",")}` : "";
      const res = await apiClient.get(`/analytics/household-comparison/${q}`);
      setData(res.data);
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchComparison();
  }, []);

  const toggleHousehold = (cid) => {
    const next = selectedIds.includes(cid) ? selectedIds.filter((x) => x !== cid) : [...selectedIds.slice(-3), cid];
    setSelectedIds(next);
    fetchComparison(next);
  };

  return (
    <DashboardLayout
      title="Household Consumption Comparison & Benchmarking"
      subtitle="Compare household usage against area/category peers while strictly protecting consumer privacy"
    >
      {err && <AlertPanel type="error" message={err} />}

      {loading ? (
        <LoadingState />
      ) : data?.mode === "CONSUMER_BENCHMARK" ? (
        <>
          <AlertPanel
            type="info"
            title="Privacy-Protected Consumer Benchmark"
            message={`Comparing your personal connection (${data.consumer_id}) against anonymized aggregated averages for ${data.category} consumers and ${data.service_area}.`}
          />
          <ChartContainer title="My Monthly Usage vs. Area & Category Benchmarks" subtitle="kWh per billing period">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.monthly_comparison || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="my_kwh" stroke="#0B2D52" strokeWidth={2.5} name="My Household kWh" />
                <Line type="monotone" dataKey="area_avg_kwh" stroke="#0284C7" strokeWidth={2} name="Area Average kWh" />
                <Line type="monotone" dataKey="category_avg_kwh" stroke="#0D9488" strokeWidth={2} name="Category Average kWh" />
              </LineChart>
            </ResponsiveContainer>
          </ChartContainer>
          <DataTable
            data={data.monthly_comparison || []}
            columns={[
              { key: "period", label: "Billing Period" },
              { key: "my_kwh", label: "My Usage (kWh)" },
              { key: "area_avg_kwh", label: "Area Average (kWh)" },
              { key: "category_avg_kwh", label: "Category Average (kWh)" },
            ]}
          />
        </>
      ) : (
        <>
          <div className="utility-panel p-4 space-y-2">
            <div className="text-xs font-bold uppercase text-[#0B2D52]">
              Select up to 4 Households to Compare Monthly Trajectories
            </div>
            <div className="flex flex-wrap gap-2 max-h-32 overflow-y-auto">
              {(data?.households || []).slice(0, 20).map((h) => (
                <button
                  key={h.consumer_id}
                  type="button"
                  onClick={() => toggleHousehold(h.consumer_id)}
                  className={`px-2.5 py-1 rounded text-xs border ${
                    selectedIds.includes(h.consumer_id)
                      ? "bg-[#0F3A68] text-white border-[#0F3A68]"
                      : "bg-slate-50 text-slate-700 border-slate-300 hover:bg-slate-100"
                  }`}
                >
                  {h.consumer_id} ({h.avg_daily_kwh} kWh/d)
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <ChartContainer title="High-Consumption Households" subtitle="Top consumers by total kWh">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data?.high_consumption_households || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="consumer_id" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="total_kwh" fill="#D97706" name="Total kWh" />
                </BarChart>
              </ResponsiveContainer>
            </ChartContainer>

            <ChartContainer title="Energy-Efficient Households" subtitle="Lowest consumption households in scope">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data?.energy_efficient_households || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="consumer_id" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="total_kwh" fill="#0D9488" name="Total kWh" />
                </BarChart>
              </ResponsiveContainer>
            </ChartContainer>
          </div>

          <DataTable
            data={data?.households || []}
            columns={[
              { key: "consumer_id", label: "Consumer ID" },
              { key: "full_name", label: "Consumer Name" },
              { key: "category", label: "Category" },
              { key: "household_type", label: "Type" },
              { key: "service_area", label: "Service Area" },
              { key: "avg_daily_kwh", label: "Avg Daily kWh" },
              { key: "peak_daily_kwh", label: "Peak Daily kWh" },
              { key: "total_kwh", label: "Total kWh" },
            ]}
          />
        </>
      )}
    </DashboardLayout>
  );
}
