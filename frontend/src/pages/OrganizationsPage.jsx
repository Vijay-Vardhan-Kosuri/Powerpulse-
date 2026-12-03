/** @page OrganizationsPage — DISCOM organizations, operational divisions, and feeder service areas. */
import React, { useEffect, useState } from "react";
import { Building2, Plus } from "lucide-react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";
import DataTable from "../components/DataTable";
import LoadingState from "../components/LoadingState";
import { useAuth } from "../context/AuthContext";

export default function OrganizationsPage() {
  const { user } = useAuth();
  const [orgs, setOrgs] = useState([]);
  const [divisions, setDivisions] = useState([]);
  const [areas, setAreas] = useState([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const [orgForm, setOrgForm] = useState({ code: "", name: "", state: "", contact_email: "", contact_phone: "" });
  const [areaForm, setAreaForm] = useState({ organization: "", division: "", code: "", name: "", substation_name: "", feeder_code: "", peak_capacity_kw: 5000 });
  const [divForm, setDivForm] = useState({ organization: "", code: "", name: "", district: "", head_name: "" });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [o, d, a] = await Promise.all([
        apiClient.get("/organizations/"),
        apiClient.get("/divisions/"),
        apiClient.get("/service-areas/"),
      ]);
      const oList = o.data.results || o.data || [];
      const dList = d.data.results || d.data || [];
      setOrgs(oList);
      setDivisions(dList);
      setAreas(a.data.results || a.data || []);
      if (oList[0]) {
        setDivForm((f) => ({ ...f, organization: f.organization || String(oList[0].id) }));
        setAreaForm((f) => ({
          ...f,
          organization: f.organization || String(oList[0].id),
          division: f.division || (dList[0] ? String(dList[0].id) : ""),
        }));
      }
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const createOrg = async (e) => {
    e.preventDefault();
    try {
      await apiClient.post("/organizations/", orgForm);
      setMsg("Organization added.");
      setOrgForm({ code: "", name: "", state: "", contact_email: "", contact_phone: "" });
      loadAll();
    } catch (e2) { setErr(getApiErrorMessage(e2)); }
  };

  const createDivision = async (e) => {
    e.preventDefault();
    try {
      await apiClient.post("/divisions/", { ...divForm, organization: Number(divForm.organization) });
      setMsg("Operational division created.");
      setDivForm({ ...divForm, code: "", name: "", district: "", head_name: "" });
      loadAll();
    } catch (e2) { setErr(getApiErrorMessage(e2)); }
  };

  const createArea = async (e) => {
    e.preventDefault();
    try {
      await apiClient.post("/service-areas/", {
        ...areaForm,
        organization: Number(areaForm.organization),
        division: Number(areaForm.division),
        peak_capacity_kw: Number(areaForm.peak_capacity_kw),
      });
      setMsg("Service area / feeder registered.");
      setAreaForm({ ...areaForm, code: "", name: "", substation_name: "", feeder_code: "" });
      loadAll();
    } catch (e2) { setErr(getApiErrorMessage(e2)); }
  };

  return (
    <DashboardLayout
      title="DISCOM Organizations, Divisions & Service Areas"
      subtitle="Manage electricity distribution entities, operational circles, substations, and feeders"
    >
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      {user?.role_code === "SUPER_ADMIN" && (
        <form onSubmit={createOrg} className="utility-panel p-4 space-y-3">
          <div className="flex items-center gap-2 text-sm font-bold text-[#0B2D52]">
            <Building2 className="w-4 h-4 text-[#0284C7]" /> Register Distribution Company (DISCOM)
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-5 gap-2">
            <input required placeholder="Code (e.g. EPDCL)" className="utility-input" value={orgForm.code} onChange={(e) => setOrgForm({ ...orgForm, code: e.target.value.toUpperCase() })} />
            <input required placeholder="Organization Name" className="utility-input sm:col-span-2" value={orgForm.name} onChange={(e) => setOrgForm({ ...orgForm, name: e.target.value })} />
            <input required placeholder="State" className="utility-input" value={orgForm.state} onChange={(e) => setOrgForm({ ...orgForm, state: e.target.value })} />
            <button type="submit" className="utility-btn-primary"><Plus className="w-4 h-4" /> Add DISCOM</button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <form onSubmit={createDivision} className="utility-panel p-4 space-y-2.5">
          <div className="text-xs font-bold uppercase text-[#0B2D52]">Add Operational Division</div>
          <div className="grid grid-cols-2 gap-2">
            <select className="utility-input" value={divForm.organization} onChange={(e) => setDivForm({ ...divForm, organization: e.target.value })}>
              {orgs.map((o) => <option key={o.id} value={o.id}>{o.code}</option>)}
            </select>
            <input required placeholder="Division Code" className="utility-input" value={divForm.code} onChange={(e) => setDivForm({ ...divForm, code: e.target.value })} />
            <input required placeholder="Division Name" className="utility-input" value={divForm.name} onChange={(e) => setDivForm({ ...divForm, name: e.target.value })} />
            <input required placeholder="District" className="utility-input" value={divForm.district} onChange={(e) => setDivForm({ ...divForm, district: e.target.value })} />
          </div>
          <button type="submit" className="utility-btn-secondary">Add Division</button>
        </form>

        <form onSubmit={createArea} className="utility-panel p-4 space-y-2.5">
          <div className="text-xs font-bold uppercase text-[#0B2D52]">Add Service Area / Feeder</div>
          <div className="grid grid-cols-2 gap-2">
            <select className="utility-input" value={areaForm.division} onChange={(e) => setAreaForm({ ...areaForm, division: e.target.value })}>
              {divisions.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
            <input required placeholder="Area Code" className="utility-input" value={areaForm.code} onChange={(e) => setAreaForm({ ...areaForm, code: e.target.value })} />
            <input required placeholder="Service Area Name" className="utility-input" value={areaForm.name} onChange={(e) => setAreaForm({ ...areaForm, name: e.target.value })} />
            <input placeholder="Substation / Feeder" className="utility-input" value={areaForm.substation_name} onChange={(e) => setAreaForm({ ...areaForm, substation_name: e.target.value })} />
          </div>
          <button type="submit" className="utility-btn-secondary">Add Service Area</button>
        </form>
      </div>

      {loading ? <LoadingState /> : (
        <div className="space-y-4">
          <DataTable
            data={orgs}
            columns={[
              { key: "code", label: "DISCOM Code" },
              { key: "name", label: "Organization Name" },
              { key: "state", label: "State" },
              { key: "division_count", label: "Divisions" },
              { key: "consumer_count", label: "Consumers" },
            ]}
          />
          <DataTable
            data={areas}
            columns={[
              { key: "code", label: "Area Code" },
              { key: "name", label: "Service Area" },
              { key: "division_name", label: "Division" },
              { key: "substation_name", label: "Substation" },
              { key: "feeder_code", label: "Feeder" },
              { key: "peak_capacity_kw", label: "Peak Capacity (kW)" },
            ]}
          />
        </div>
      )}
    </DashboardLayout>
  );
}
