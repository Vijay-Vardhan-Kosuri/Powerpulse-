/** @page ConsumersPage — Authorized consumer and electricity meter management registry. */
import React, { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";
import DataTable from "../components/DataTable";
import FilterPanel from "../components/FilterPanel";
import LoadingState from "../components/LoadingState";
import SearchBar from "../components/SearchBar";
import { useAuth } from "../context/AuthContext";

export default function ConsumersPage() {
  const { hasPermission } = useAuth();
  const [consumers, setConsumers] = useState([]);
  const [orgs, setOrgs] = useState([]);
  const [areas, setAreas] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [catFilter, setCatFilter] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const [form, setForm] = useState({
    consumer_id: "",
    full_name: "",
    organization: "",
    service_area: "",
    category: "RESIDENTIAL",
    household_type: "2BHK",
    sanctioned_load_kw: 3.0,
    household_size: 4,
    district: "",
    address: "",
  });

  const loadData = async () => {
    setLoading(true);
    try {
      const [cRes, oRes, aRes] = await Promise.all([
        apiClient.get("/consumers/?page_size=200"),
        apiClient.get("/organizations/").catch(() => ({ data: [] })),
        apiClient.get("/service-areas/").catch(() => ({ data: [] })),
      ]);
      setConsumers(cRes.data.results || cRes.data || []);
      const oList = oRes.data.results || oRes.data || [];
      const aList = aRes.data.results || aRes.data || [];
      setOrgs(oList);
      setAreas(aList);
      if (oList[0] && !form.organization) {
        setForm((f) => ({ ...f, organization: String(oList[0].id), service_area: aList[0] ? String(aList[0].id) : "" }));
      }
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setErr("");
    setMsg("");
    try {
      await apiClient.post("/consumers/", {
        ...form,
        organization: Number(form.organization),
        service_area: form.service_area ? Number(form.service_area) : null,
        sanctioned_load_kw: Number(form.sanctioned_load_kw),
        household_size: Number(form.household_size),
      });
      setMsg("Consumer and smart meter registered.");
      setShowCreate(false);
      setForm({ ...form, consumer_id: "", full_name: "", address: "" });
      loadData();
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
    }
  };

  const filtered = consumers.filter((c) => {
    const q = search.toLowerCase();
    const matchQ = !q || c.consumer_id.toLowerCase().includes(q) || c.full_name.toLowerCase().includes(q) || (c.district || "").toLowerCase().includes(q);
    const matchCat = !catFilter || c.category === catFilter;
    return matchQ && matchCat;
  });

  return (
    <DashboardLayout
      title="Electricity Consumer & Meter Registry"
      subtitle="Authorized service connections, sanctioned load, categories, and meters"
      actions={
        hasPermission("consumers.manage") && (
          <button type="button" onClick={() => setShowCreate((v) => !v)} className="utility-btn-primary">
            <Plus className="w-4 h-4" /> Register Consumer
          </button>
        )
      }
    >
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      {showCreate && (
        <form onSubmit={handleCreate} className="utility-panel p-4 space-y-3">
          <h3 className="text-sm font-bold text-[#0B2D52]">Register Electricity Consumer</h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <input required placeholder="Consumer ID (e.g. APSPDCL-2001)" className="utility-input" value={form.consumer_id} onChange={(e) => setForm({ ...form, consumer_id: e.target.value })} />
            <input required placeholder="Full Name" className="utility-input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            <select className="utility-input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
              <option value="RESIDENTIAL">Residential</option>
              <option value="COMMERCIAL">Commercial</option>
              <option value="INDUSTRIAL">Industrial</option>
              <option value="AGRICULTURAL">Agricultural</option>
              <option value="INSTITUTIONAL">Institutional</option>
            </select>
            <select className="utility-input" value={form.organization} onChange={(e) => setForm({ ...form, organization: e.target.value })}>
              {orgs.map((o) => <option key={o.id} value={o.id}>{o.code}</option>)}
            </select>
            <select className="utility-input" value={form.service_area} onChange={(e) => setForm({ ...form, service_area: e.target.value })}>
              {areas.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
            <input placeholder="District" className="utility-input" value={form.district} onChange={(e) => setForm({ ...form, district: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowCreate(false)} className="utility-btn-secondary">Cancel</button>
            <button type="submit" className="utility-btn-primary">Create Consumer</button>
          </div>
        </form>
      )}

      <FilterPanel onReset={() => { setSearch(""); setCatFilter(""); }}>
        <div className="sm:col-span-2">
          <label className="block text-[11px] font-semibold text-slate-600 mb-1">Search Consumers</label>
          <SearchBar value={search} onChange={setSearch} placeholder="Consumer ID, name, or district..." />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-600 mb-1">Category</label>
          <select className="utility-input" value={catFilter} onChange={(e) => setCatFilter(e.target.value)}>
            <option value="">All Categories</option>
            <option value="RESIDENTIAL">Residential</option>
            <option value="COMMERCIAL">Commercial</option>
            <option value="INDUSTRIAL">Industrial</option>
            <option value="AGRICULTURAL">Agricultural</option>
            <option value="INSTITUTIONAL">Institutional</option>
          </select>
        </div>
      </FilterPanel>

      {loading ? <LoadingState /> : (
        <DataTable
          data={filtered}
          columns={[
            { key: "consumer_id", label: "Consumer ID" },
            { key: "full_name", label: "Name" },
            { key: "category", label: "Category" },
            { key: "household_type", label: "Type" },
            { key: "service_area_name", label: "Service Area" },
            { key: "sanctioned_load_kw", label: "Load (kW)" },
            {
              key: "meters",
              label: "Meter ID",
              sortable: false,
              render: (r) => (r.meters || []).map((m) => m.meter_id).join(", ") || "—",
            },
            {
              key: "is_synthetic_demo",
              label: "Origin",
              render: (r) => (
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${r.is_synthetic_demo ? "bg-slate-200 text-slate-700" : "bg-teal-100 text-teal-800"}`}>
                  {r.is_synthetic_demo ? "Synthetic Demo" : "Verified"}
                </span>
              ),
            },
          ]}
        />
      )}
    </DashboardLayout>
  );
}
