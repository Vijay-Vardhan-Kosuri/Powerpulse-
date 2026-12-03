/** @page BillingPage — Official utility bills, slab generation, and variation audit ledger. */
import React, { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";
import DataTable from "../components/DataTable";
import FilterPanel from "../components/FilterPanel";
import LoadingState from "../components/LoadingState";
import { useAuth } from "../context/AuthContext";

export default function BillingPage() {
  const { hasPermission } = useAuth();
  const [bills, setBills] = useState([]);
  const [consumers, setConsumers] = useState([]);
  const [onlyAnomalies, setOnlyAnomalies] = useState(false);
  const [billTypeFilter, setBillTypeFilter] = useState("");
  const [genForm, setGenForm] = useState({ consumer_id: "", billing_month: new Date().getMonth() + 1, billing_year: new Date().getFullYear(), units_kwh: "" });
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const loadBills = async () => {
    setLoading(true);
    try {
      const [bRes, cRes] = await Promise.all([
        apiClient.get("/bills/?page_size=200"),
        apiClient.get("/consumers/?page_size=200").catch(() => ({ data: [] })),
      ]);
      setBills(bRes.data.results || bRes.data || []);
      const cList = cRes.data.results || cRes.data || [];
      setConsumers(cList);
      if (cList[0] && !genForm.consumer_id) {
        setGenForm((f) => ({ ...f, consumer_id: String(cList[0].id) }));
      }
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadBills();
  }, []);

  const handleGenerate = async (e) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      const payload = {
        consumer_id: Number(genForm.consumer_id),
        billing_month: Number(genForm.billing_month),
        billing_year: Number(genForm.billing_year),
      };
      if (genForm.units_kwh !== "") payload.units_kwh = Number(genForm.units_kwh);
      const res = await apiClient.post("/bills/generate_monthly_bill/", payload);
      setMsg(`Generated official bill ${res.data.bill_number} (Rs. ${res.data.total_amount}).`);
      loadBills();
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
    }
  };

  const filtered = bills.filter((b) => {
    if (onlyAnomalies && !b.is_anomalous_variation) return false;
    if (billTypeFilter && b.bill_type !== billTypeFilter) return false;
    return true;
  });

  return (
    <DashboardLayout
      title="Electricity Billing History & Variation Audit"
      subtitle="Review official utility bills, ML-estimated bill predictions, and abnormal billing period variations"
    >
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      {hasPermission("billing.manage") && (
        <form onSubmit={handleGenerate} className="utility-panel p-4 space-y-3">
          <div className="text-xs font-bold uppercase text-[#0B2D52]">Generate Monthly Official Bill (Slab Tariff)</div>
          <div className="grid grid-cols-1 sm:grid-cols-5 gap-2 items-end">
            <select className="utility-input sm:col-span-2" value={genForm.consumer_id} onChange={(e) => setGenForm({ ...genForm, consumer_id: e.target.value })}>
              {consumers.map((c) => <option key={c.id} value={c.id}>{c.consumer_id} — {c.full_name}</option>)}
            </select>
            <input type="number" min="1" max="12" className="utility-input" placeholder="Month" value={genForm.billing_month} onChange={(e) => setGenForm({ ...genForm, billing_month: e.target.value })} />
            <input type="number" step="0.1" className="utility-input" placeholder="Units kWh (blank=DB sum)" value={genForm.units_kwh} onChange={(e) => setGenForm({ ...genForm, units_kwh: e.target.value })} />
            <button type="submit" className="utility-btn-primary"><Plus className="w-4 h-4" /> Generate Bill</button>
          </div>
        </form>
      )}

      <FilterPanel onReset={() => { setOnlyAnomalies(false); setBillTypeFilter(""); }}>
        <div>
          <label className="block text-[11px] font-semibold text-slate-600 mb-1">Bill Classification</label>
          <select className="utility-input" value={billTypeFilter} onChange={(e) => setBillTypeFilter(e.target.value)}>
            <option value="">All Records</option>
            <option value="OFFICIAL_UTILITY_BILL">Official Utility Bill</option>
            <option value="ESTIMATED_PREDICTION">Estimated Prediction (Non-Official)</option>
          </select>
        </div>
        <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 pb-2">
          <input type="checkbox" checked={onlyAnomalies} onChange={(e) => setOnlyAnomalies(e.target.checked)} />
          Show Unusual Bill Variations Only
        </label>
      </FilterPanel>

      {loading ? <LoadingState /> : (
        <DataTable
          data={filtered}
          columns={[
            { key: "bill_number", label: "Bill / Ref No." },
            { key: "consumer_code", label: "Consumer ID" },
            { key: "billing_month", label: "Period", render: (r) => `${r.billing_year}-${String(r.billing_month).padStart(2, "0")}` },
            { key: "total_units_kwh", label: "Units (kWh)" },
            { key: "total_amount", label: "Total (Rs.)", render: (r) => `Rs. ${Number(r.total_amount).toFixed(2)}` },
            {
              key: "bill_type",
              label: "Type",
              render: (r) => (
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                  r.bill_type === "OFFICIAL_UTILITY_BILL" ? "bg-blue-100 text-blue-900" : "bg-amber-100 text-amber-900"
                }`}>
                  {r.bill_type === "OFFICIAL_UTILITY_BILL" ? "Official Bill" : "Estimated Prediction"}
                </span>
              ),
            },
            { key: "status", label: "Status" },
            {
              key: "is_anomalous_variation",
              label: "Variation Flag",
              render: (r) => r.is_anomalous_variation ? <span className="text-red-700 font-bold">{r.variation_notes || "Unusual"}</span> : "Normal",
            },
          ]}
        />
      )}
    </DashboardLayout>
  );
}
