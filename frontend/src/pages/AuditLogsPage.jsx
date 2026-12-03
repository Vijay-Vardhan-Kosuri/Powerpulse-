/** @page AuditLogsPage — Super Admin immutable RBAC and API audit trail viewer. */
import React, { useEffect, useState } from "react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";
import DataTable from "../components/DataTable";
import FilterPanel from "../components/FilterPanel";
import LoadingState from "../components/LoadingState";
import SearchBar from "../components/SearchBar";

export default function AuditLogsPage() {
  const [logs, setLogs] = useState([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  useEffect(() => {
    apiClient
      .get("/audit-logs/?page_size=150")
      .then((res) => setLogs(res.data.results || res.data || []))
      .catch((e) => setErr(getApiErrorMessage(e)))
      .finally(() => setLoading(false));
  }, []);

  const filtered = logs.filter((l) => {
    const q = search.toLowerCase();
    const matchQ = !q || l.username_snapshot?.toLowerCase().includes(q) || l.action?.toLowerCase().includes(q) || l.resource_type?.toLowerCase().includes(q);
    const matchS = !statusFilter || l.status === statusFilter;
    return matchQ && matchS;
  });

  return (
    <DashboardLayout title="System Audit Logs" subtitle="Immutable security, RBAC access, dataset, and ML operation trail">
      {err && <AlertPanel type="error" message={err} />}

      <FilterPanel onReset={() => { setSearch(""); setStatusFilter(""); }}>
        <div className="sm:col-span-2">
          <label className="block text-[11px] font-semibold text-slate-600 mb-1">Search Audit Trail</label>
          <SearchBar value={search} onChange={setSearch} placeholder="Username, action, or resource..." />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-600 mb-1">Status</label>
          <select className="utility-input" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All</option>
            <option value="SUCCESS">Success</option>
            <option value="DENIED">Denied</option>
            <option value="FAILED">Failed</option>
          </select>
        </div>
      </FilterPanel>

      {loading ? <LoadingState /> : (
        <DataTable
          data={filtered}
          columns={[
            { key: "created_at", label: "Timestamp", render: (r) => new Date(r.created_at).toLocaleString() },
            { key: "username_snapshot", label: "User" },
            { key: "role_snapshot", label: "Role" },
            { key: "action", label: "Action" },
            { key: "resource_type", label: "Resource" },
            { key: "resource_id", label: "Resource ID" },
            {
              key: "status",
              label: "Outcome",
              render: (r) => (
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                  r.status === "SUCCESS" ? "bg-teal-100 text-teal-800" : r.status === "DENIED" ? "bg-amber-100 text-amber-800" : "bg-red-100 text-red-800"
                }`}>
                  {r.status}
                </span>
              ),
            },
          ]}
        />
      )}
    </DashboardLayout>
  );
}
