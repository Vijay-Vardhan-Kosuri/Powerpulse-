/** @page AnalyticsPage — Multi-dimensional temporal, area, seasonal, and heatmap consumption analytics. */
import React, { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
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
import DateRangePicker from "../components/DateRangePicker";
import FilterPanel from "../components/FilterPanel";
import LoadingState from "../components/LoadingState";
import MetricCard from "../components/MetricCard";

const PIE_COLORS = ["#0B2D52", "#0284C7", "#0D9488", "#D97706", "#64748B"];

export default function AnalyticsPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [category, setCategory] = useState("");

  const fetchAnalytics = async () => {
    setLoading(true);
    setErr("");
    try {
      const params = new URLSearchParams();
      if (startDate) params.append("start_date", startDate);
      if (endDate) params.append("end_date", endDate);
      if (category) params.append("category", category);
      const res = await apiClient.get(`/analytics/consumption/?${params.toString()}`);
      setData(res.data);
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAnalytics();
  }, [startDate, endDate, category]);

  return (
    <DashboardLayout
      title="Electricity Consumption Analytics"
      subtitle="Multi-dimensional temporal, geographic, seasonal, and category consumption analysis"
    >
      {err && <AlertPanel type="error" message={err} />}

      <FilterPanel onReset={() => { setStartDate(""); setEndDate(""); setCategory(""); }}>
        <div className="sm:col-span-2">
          <DateRangePicker
            startDate={startDate}
            endDate={endDate}
            onStartChange={setStartDate}
            onEndChange={setEndDate}
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-600 mb-1">Consumer Category</label>
          <select className="utility-input" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All Categories</option>
            <option value="RESIDENTIAL">Residential</option>
            <option value="COMMERCIAL">Commercial</option>
            <option value="INDUSTRIAL">Industrial</option>
            <option value="AGRICULTURAL">Agricultural</option>
            <option value="INSTITUTIONAL">Institutional</option>
          </select>
        </div>
      </FilterPanel>

      {loading ? (
        <LoadingState />
      ) : data?.empty ? (
        <AlertPanel type="info" message={data.message} />
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <MetricCard title="Filtered Records" value={(data?.total_records ?? 0).toLocaleString()} tone="navy" />
            <MetricCard title="Total Consumption" value={(data?.total_kwh ?? 0).toLocaleString()} unit="kWh" tone="blue" />
            <MetricCard title="Average Per Record" value={data?.avg_kwh ?? 0} unit="kWh" tone="teal" />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <ChartContainer title="Daily Consumption Trend (Last 90 Days)" subtitle="Aggregate daily kWh">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data?.daily || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="total_kwh" stroke="#0B2D52" strokeWidth={2} dot={false} name="Daily kWh" />
                </LineChart>
              </ResponsiveContainer>
            </ChartContainer>

            <ChartContainer title="Monthly & Seasonal Consumption" subtitle="Monthly totals vs averages">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data?.monthly || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Area type="monotone" dataKey="total_kwh" stroke="#0284C7" fill="#bae6fd" name="Monthly kWh" />
                </AreaChart>
              </ResponsiveContainer>
            </ChartContainer>

            <ChartContainer title="Seasonal Pattern & Weekday vs Weekend" subtitle="Seasonal total kWh">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data?.seasonal || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="season" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="total_kwh" fill="#0D9488" name="Seasonal kWh" />
                </BarChart>
              </ResponsiveContainer>
            </ChartContainer>

            {data?.by_category?.length > 0 ? (
              <ChartContainer title="Consumption Share by Consumer Category" subtitle="Distribution across tariff segments">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={data.by_category} dataKey="total_kwh" nameKey="category" cx="50%" cy="50%" outerRadius={90} label>
                      {data.by_category.map((_, idx) => (
                        <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </ChartContainer>
            ) : (
              <ChartContainer title="Weekday vs Weekend Average Usage" subtitle="Daily average comparison (kWh)">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data?.weekday_vs_weekend || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="segment" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="avg_kwh" fill="#0F3A68" name="Avg kWh" />
                  </BarChart>
                </ResponsiveContainer>
              </ChartContainer>
            )}
          </div>

          {data?.by_area?.length > 0 && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <ChartContainer title="Area-Wise Consumption" subtitle="Service area / feeder totals">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.by_area}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="service_area" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="total_kwh" fill="#1E40AF" name="Total kWh" />
                  </BarChart>
                </ResponsiveContainer>
              </ChartContainer>

              <ChartContainer title="District-Wise Consumption" subtitle="Administrative district load">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data?.by_district || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="district" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="total_kwh" fill="#D97706" name="Total kWh" />
                  </BarChart>
                </ResponsiveContainer>
              </ChartContainer>
            </div>
          )}

          {/* Day of Week x Month Intensity Matrix (CSS Heatmap) */}
          {data?.heatmap?.length > 0 && (
            <div className="utility-panel p-4">
              <h3 className="text-sm font-bold text-[#0B2D52] mb-1">Consumption Intensity Heatmap (Day of Week × Month)</h3>
              <p className="text-xs text-slate-500 mb-3">Average daily kWh by weekday and calendar month</p>
              <div className="overflow-x-auto">
                <HeatmapGrid items={data.heatmap} />
              </div>
            </div>
          )}

          {data?.top_households?.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-sm font-bold text-[#0B2D52]">Top Electricity Consumers in Scope</h3>
              <DataTable
                data={data.top_households}
                columns={[
                  { key: "consumer_id", label: "Consumer ID" },
                  { key: "consumer_name", label: "Consumer Name" },
                  { key: "category", label: "Category" },
                  { key: "total_kwh", label: "Total kWh" },
                  { key: "avg_kwh", label: "Avg kWh / Record" },
                ]}
              />
            </div>
          )}
        </>
      )}
    </DashboardLayout>
  );
}

function HeatmapGrid({ items }) {
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const months = Array.from(new Set(items.map((i) => i.month))).sort((a, b) => a - b);
  const maxVal = Math.max(...items.map((i) => i.avg_kwh), 1);
  const lookup = {};
  items.forEach((i) => {
    lookup[`${i.day_of_week}-${i.month}`] = i.avg_kwh;
  });

  return (
    <table className="text-xs border-collapse w-full">
      <thead>
        <tr>
          <th className="p-1.5 text-left text-slate-600">Day</th>
          {months.map((m) => (
            <th key={m} className="p-1.5 text-center text-slate-600">M{m}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {days.map((dName, dIdx) => (
          <tr key={dName}>
            <td className="p-1.5 font-semibold text-slate-700">{dName}</td>
            {months.map((m) => {
              const val = lookup[`${dIdx}-${m}`] ?? 0;
              const intensity = Math.min(1, val / maxVal);
              const bg = `rgba(15, 58, 104, ${(0.12 + intensity * 0.78).toFixed(2)})`;
              return (
                <td
                  key={m}
                  className="p-1.5 text-center border border-white rounded"
                  style={{ backgroundColor: bg, color: intensity > 0.5 ? "#fff" : "#0f172a" }}
                >
                  {val ? val.toFixed(1) : "—"}
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
