/** @page DashboardPage — Role-adaptive dynamic dashboard powered by live backend analytics. */
import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Building2,
  Cpu,
  Database,
  Home,
  Lightbulb,
  Receipt,
  TrendingUp,
  Wrench,
  Zap,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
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

export default function DashboardPage() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    setLoading(true);
    apiClient
      .get("/dashboard/summary/")
      .then((res) => setData(res.data))
      .catch((err) => setError(getApiErrorMessage(err, "Failed to load dashboard metrics.")))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <DashboardLayout title="Utility Portal Dashboard" subtitle={`Role: ${user?.role_name}`}>
        <LoadingState />
      </DashboardLayout>
    );
  }

  const kpis = data?.kpis || {};
  const role = data?.role || user?.role_code;

  return (
    <DashboardLayout
      title={`${user?.role_name} Dashboard`}
      subtitle={
        data?.organization
          ? `Organization: ${data.organization} • Reference Period: ${data?.reference_period || "Live"}`
          : `Live database intelligence • Reference Period: ${data?.reference_period || "Current"}`
      }
    >
      {error && <AlertPanel type="error" message={error} />}

      {/* SUPER ADMIN DASHBOARD */}
      {role === "SUPER_ADMIN" && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <MetricCard title="Registered Consumers" value={kpis.total_consumers ?? 0} icon={Home} tone="navy" subtitle={`${kpis.total_organizations ?? 0} DISCOM organizations`} />
            <MetricCard title="Consumption Records" value={(kpis.total_records ?? 0).toLocaleString()} icon={Database} tone="blue" subtitle={`${kpis.total_datasets ?? 0} uploaded datasets`} />
            <MetricCard title="Total Consumption" value={(kpis.total_consumption_kwh ?? 0).toLocaleString()} unit="kWh" icon={Zap} tone="teal" subtitle={`Avg ${kpis.avg_household_consumption_kwh ?? 0} kWh / consumer`} />
            <MetricCard title="Active Anomalies" value={kpis.current_anomaly_count ?? 0} icon={AlertTriangle} tone="amber" subtitle={`Peak Forecast: ${kpis.peak_demand_forecast_kwh ?? 0} kWh`} />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <ChartContainer title="System-Wide Monthly Consumption Trend" subtitle="Aggregated kWh across all DISCOMs">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data?.monthly_trend || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Area type="monotone" dataKey="total_kwh" stroke="#0F3A68" fill="#bae6fd" name="Total kWh" />
                </AreaChart>
              </ResponsiveContainer>
            </ChartContainer>

            <ChartContainer title="Service Area Consumption Breakdown" subtitle="Top feeders and operational areas">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data?.area_breakdown || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="service_area" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="total_kwh" fill="#0284C7" name="Total kWh" />
                </BarChart>
              </ResponsiveContainer>
            </ChartContainer>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="space-y-2">
              <h2 className="text-sm font-bold text-[#0B2D52]">Production ML Model Performance Summary</h2>
              <DataTable
                data={data?.model_performance_summary || []}
                pageSize={5}
                columns={[
                  { key: "model_name", label: "Model" },
                  { key: "algorithm", label: "Algorithm" },
                  { key: "version_tag", label: "Version" },
                  {
                    key: "evaluations",
                    label: "Metrics",
                    sortable: false,
                    render: (r) => (r.evaluations || []).map((e) => `${e.metric_name}: ${e.metric_value}`).join(" | "),
                  },
                ]}
              />
            </div>

            <div className="space-y-2">
              <h2 className="text-sm font-bold text-[#0B2D52]">Recent System Audit Activities</h2>
              <DataTable
                data={data?.recent_activities || []}
                pageSize={5}
                columns={[
                  { key: "username_snapshot", label: "User" },
                  { key: "action", label: "Action" },
                  { key: "resource_type", label: "Resource" },
                  { key: "status", label: "Status" },
                ]}
              />
            </div>
          </div>
        </>
      )}

      {/* DISCOM ADMIN DASHBOARD */}
      {role === "DISCOM_ADMIN" && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <MetricCard title="Organization Consumers" value={kpis.total_consumers ?? 0} icon={Home} tone="navy" subtitle={`${kpis.total_service_areas ?? 0} service areas`} />
            <MetricCard title="Organization Consumption" value={(kpis.total_consumption_kwh ?? 0).toLocaleString()} unit="kWh" icon={Zap} tone="blue" />
            <MetricCard title="Peak Demand Forecast" value={(kpis.peak_demand_forecast_kwh ?? 0).toLocaleString()} unit="kWh" icon={TrendingUp} tone="teal" subtitle={`Monthly Est: ${kpis.predicted_monthly_demand_kwh ?? 0} kWh`} />
            <MetricCard title="Abnormal Alerts" value={kpis.abnormal_alerts_count ?? 0} icon={AlertTriangle} tone="amber" subtitle={`${kpis.pending_inspections ?? 0} pending inspections`} />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <ChartContainer title="Monthly Demand Trend" subtitle="Organization-wide consumption trajectory">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data?.monthly_trend || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Area type="monotone" dataKey="total_kwh" stroke="#0B2D52" fill="#93c5fd" name="Total kWh" />
                </AreaChart>
              </ResponsiveContainer>
            </ChartContainer>

            <ChartContainer title="Area-Wise Electricity Consumption" subtitle="Consumption by feeder/service area">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data?.area_breakdown || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="service_area" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="total_kwh" fill="#0D9488" name="Total kWh" />
                </BarChart>
              </ResponsiveContainer>
            </ChartContainer>
          </div>

          <div className="space-y-2">
            <h2 className="text-sm font-bold text-[#0B2D52]">High-Consumption Households (Current Reference Month)</h2>
            <DataTable
              data={data?.high_consumption_households || []}
              pageSize={8}
              columns={[
                { key: "consumer_id", label: "Consumer ID" },
                { key: "full_name", label: "Consumer Name" },
                { key: "category", label: "Category" },
                { key: "service_area", label: "Service Area" },
                { key: "monthly_kwh", label: "Monthly kWh" },
              ]}
            />
          </div>
        </>
      )}

      {/* DATA SCIENTIST DASHBOARD */}
      {role === "DATA_SCIENTIST" && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <MetricCard title="Datasets Uploaded" value={kpis.total_datasets ?? 0} icon={Database} tone="navy" subtitle={`${kpis.completed_datasets ?? 0} processed`} />
            <MetricCard title="Total Records" value={(kpis.total_records ?? 0).toLocaleString()} icon={Activity} tone="blue" />
            <MetricCard title="Trained Model Versions" value={kpis.trained_model_versions ?? 0} icon={Cpu} tone="teal" subtitle={`${kpis.production_models ?? 0} active in production`} />
            <MetricCard title="Anomalies Flagged" value={kpis.anomalies_flagged ?? 0} icon={AlertTriangle} tone="amber" />
          </div>

          <ChartContainer title="Dataset Consumption Distribution Over Months" subtitle="Time-series volume across ingested records">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data?.monthly_trend || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Area type="monotone" dataKey="total_kwh" stroke="#0284C7" fill="#e0f2fe" name="Total kWh" />
              </AreaChart>
            </ResponsiveContainer>
          </ChartContainer>

          <div className="space-y-2">
            <h2 className="text-sm font-bold text-[#0B2D52]">Recent ML Model Versions &amp; Evaluation Metrics</h2>
            <DataTable
              data={data?.recent_models || []}
              pageSize={6}
              columns={[
                { key: "model_name", label: "Model" },
                { key: "task_type", label: "Task" },
                { key: "algorithm", label: "Algorithm" },
                { key: "version_tag", label: "Version" },
                { key: "training_sample_count", label: "Samples" },
                {
                  key: "evaluations",
                  label: "Evaluation",
                  sortable: false,
                  render: (r) => (r.evaluations || []).map((e) => `${e.metric_name}: ${e.metric_value}`).join(" | "),
                },
              ]}
            />
          </div>
        </>
      )}

      {/* ELECTRICAL ENGINEER DASHBOARD */}
      {role === "ELECTRICAL_ENGINEER" && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <MetricCard title="Total Grid Load" value={(kpis.total_consumption_kwh ?? 0).toLocaleString()} unit="kWh" icon={Zap} tone="navy" />
            <MetricCard title="Peak Demand Forecast" value={(kpis.peak_demand_forecast_kwh ?? 0).toLocaleString()} unit="kWh" icon={TrendingUp} tone="blue" />
            <MetricCard title="Active Anomalies" value={kpis.active_anomalies ?? 0} icon={AlertTriangle} tone="amber" subtitle={`${kpis.critical_alerts ?? 0} critical`} />
            <MetricCard title="Monitored Feeders / Areas" value={kpis.monitored_service_areas ?? 0} icon={Building2} tone="teal" />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <ChartContainer title="Area Load Distribution" subtitle="Service area kWh load">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data?.area_breakdown || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="service_area" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="total_kwh" fill="#0F3A68" name="Total kWh" />
                </BarChart>
              </ResponsiveContainer>
            </ChartContainer>

            <div className="space-y-2">
              <h2 className="text-sm font-bold text-[#0B2D52]">High-Risk Consumption Areas</h2>
              <DataTable
                data={data?.high_risk_areas || []}
                pageSize={6}
                columns={[
                  { key: "service_area", label: "Service Area" },
                  { key: "alert_count", label: "High/Critical Alerts" },
                  { key: "avg_deviation_pct", label: "Avg Deviation %" },
                ]}
              />
            </div>
          </div>
        </>
      )}

      {/* BILLING OFFICER DASHBOARD */}
      {role === "BILLING_OFFICER" && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <MetricCard title="Assigned Consumers" value={kpis.total_consumers ?? 0} icon={Home} tone="navy" />
            <MetricCard title="Official Utility Bills" value={kpis.total_official_bills ?? 0} icon={Receipt} tone="blue" />
            <MetricCard title="Total Billed Amount" value={`Rs. ${(kpis.total_billed_amount ?? 0).toLocaleString()}`} icon={Activity} tone="teal" />
            <MetricCard title="Anomalous Bill Variations" value={kpis.anomalous_bill_variations ?? 0} icon={AlertTriangle} tone="amber" />
          </div>
          <ChartContainer title="Monthly Consumption Volume Driving Billing Cycles" subtitle="Total kWh billed per period">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.monthly_trend || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="total_kwh" fill="#0284C7" name="Monthly kWh" />
              </BarChart>
            </ResponsiveContainer>
          </ChartContainer>
        </>
      )}

      {/* FIELD INSPECTOR DASHBOARD */}
      {role === "FIELD_INSPECTOR" && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <MetricCard title="Assigned Consumers" value={kpis.assigned_consumers ?? 0} icon={Home} tone="navy" subtitle={data?.assigned_service_area} />
            <MetricCard title="Open Area Anomalies" value={kpis.open_anomalies_in_area ?? 0} icon={AlertTriangle} tone="amber" />
            <MetricCard title="Pending Inspections" value={(kpis.assigned_inspections ?? 0) + (kpis.in_progress_inspections ?? 0)} icon={Wrench} tone="blue" />
            <MetricCard title="Completed / Escalated" value={`${kpis.completed_inspections ?? 0} / ${kpis.escalated_cases ?? 0}`} icon={Activity} tone="teal" />
          </div>
          <div className="space-y-2">
            <h2 className="text-sm font-bold text-[#0B2D52]">Recent Abnormal Consumption Alerts in Assigned Area</h2>
            <DataTable
              data={data?.recent_anomalies || []}
              pageSize={8}
              columns={[
                { key: "consumer__consumer_id", label: "Consumer ID" },
                { key: "detection_date", label: "Date" },
                { key: "recorded_kwh", label: "Recorded kWh" },
                { key: "expected_kwh", label: "Expected kWh" },
                { key: "risk_level", label: "Risk" },
                { key: "investigation_status", label: "Status" },
              ]}
            />
          </div>
        </>
      )}

      {/* ELECTRICITY CONSUMER DASHBOARD */}
      {role === "ELECTRICITY_CONSUMER" && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <MetricCard
              title="Current Month Usage"
              value={kpis.current_month_consumption_kwh ?? 0}
              unit="kWh"
              icon={Zap}
              tone="navy"
              subtitle={`Consumer: ${data?.consumer_id || "N/A"}`}
            />
            <MetricCard
              title="Estimated Current Bill"
              value={`Rs. ${(kpis.estimated_current_bill ?? 0).toFixed(2)}`}
              icon={Receipt}
              tone="blue"
              badge="ESTIMATE"
              subtitle="Non-official slab estimate"
            />
            <MetricCard
              title="Previous Month Usage"
              value={kpis.previous_month_consumption_kwh ?? 0}
              unit="kWh"
              icon={Activity}
              tone="teal"
              subtitle={`${kpis.month_over_month_change_pct > 0 ? "+" : ""}${kpis.month_over_month_change_pct ?? 0}% vs previous month`}
            />
            <MetricCard
              title="Projected Month-End"
              value={kpis.predicted_monthly_consumption_kwh ?? 0}
              unit="kWh"
              icon={TrendingUp}
              tone="amber"
              subtitle={`${kpis.open_anomaly_alerts ?? 0} active usage alerts`}
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <ChartContainer title="My Monthly Electricity Usage Trend" subtitle="Historical kWh by billing month">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data?.monthly_trend || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Area type="monotone" dataKey="total_kwh" stroke="#0F3A68" fill="#bae6fd" name="My kWh" />
                </AreaChart>
              </ResponsiveContainer>
            </ChartContainer>

            <div className="utility-panel">
              <div className="utility-panel-header">
                <div className="flex items-center gap-2 text-sm font-bold text-[#0B2D52]">
                  <Lightbulb className="w-4 h-4 text-amber-600" />
                  <span>Personalized Energy-Saving Recommendations</span>
                </div>
              </div>
              <div className="divide-y divide-slate-200">
                {(data?.recommendations || []).map((r) => (
                  <div key={r.id} className="p-3.5 space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold text-slate-900">{r.title}</span>
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-amber-100 text-amber-900">
                        {r.priority}
                      </span>
                    </div>
                    <p className="text-xs text-slate-600">{r.recommendation_text}</p>
                    <div className="text-[11px] text-teal-700 font-medium">
                      Estimated Potential Savings: ~{r.estimated_savings_kwh} kWh ({r.estimated_savings_pct}%) — Estimate only
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </DashboardLayout>
  );
}
