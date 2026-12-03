/** @page UsersPage — User account creation, role assignment, and activation management. */
import React, { useEffect, useState } from "react";
import { Plus, UserCheck, UserX } from "lucide-react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import ConfirmationDialog from "../components/ConfirmationDialog";
import DashboardLayout from "../components/DashboardLayout";
import DataTable from "../components/DataTable";
import FilterPanel from "../components/FilterPanel";
import LoadingState from "../components/LoadingState";
import SearchBar from "../components/SearchBar";
import { useAuth } from "../context/AuthContext";

export default function UsersPage() {
  const { user } = useAuth();
  const [users, setUsers] = useState([]);
  const [roles, setRoles] = useState([]);
  const [orgs, setOrgs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [confirmToggle, setConfirmToggle] = useState(null);

  const [form, setForm] = useState({
    username: "",
    email: "",
    password: "",
    first_name: "",
    last_name: "",
    phone: "",
    role: "",
    organization: "",
    employee_code: "",
  });

  const loadData = async () => {
    setLoading(true);
    try {
      const [uRes, rRes, oRes] = await Promise.all([
        apiClient.get("/users/"),
        apiClient.get("/roles/"),
        apiClient.get("/organizations/"),
      ]);
      setUsers(uRes.data.results || uRes.data || []);
      const rList = rRes.data.results || rRes.data || [];
      setRoles(rList);
      const oList = oRes.data.results || oRes.data || [];
      setOrgs(oList);
      if (rList.length > 0 && !form.role) {
        const defaultRole = rList.find((r) => r.code === "ELECTRICITY_CONSUMER") || rList[0];
        setForm((f) => ({ ...f, role: String(defaultRole.id), organization: oList[0] ? String(oList[0].id) : "" }));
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
      await apiClient.post("/users/", {
        ...form,
        role: Number(form.role),
        organization: form.organization ? Number(form.organization) : null,
      });
      setMsg("User account created successfully.");
      setShowCreate(false);
      setForm({ ...form, username: "", email: "", password: "", first_name: "", last_name: "", employee_code: "" });
      loadData();
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
    }
  };

  const handleToggleActive = async () => {
    if (!confirmToggle) return;
    try {
      await apiClient.post(`/users/${confirmToggle.id}/toggle_active/`);
      setMsg(`Updated status for ${confirmToggle.username}.`);
      setConfirmToggle(null);
      loadData();
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
      setConfirmToggle(null);
    }
  };

  const filtered = users.filter((u) => {
    const q = search.toLowerCase();
    const matchText =
      !q ||
      u.username?.toLowerCase().includes(q) ||
      u.email?.toLowerCase().includes(q) ||
      `${u.first_name} ${u.last_name}`.toLowerCase().includes(q);
    const matchRole = !roleFilter || u.role_code === roleFilter;
    return matchText && matchRole;
  });

  const assignableRoles =
    user?.role_code === "SUPER_ADMIN"
      ? roles
      : roles.filter((r) => !["SUPER_ADMIN", "DISCOM_ADMIN", "DATA_SCIENTIST"].includes(r.code));

  return (
    <DashboardLayout
      title="User & Access Account Management"
      subtitle="Manage utility officers, analysts, inspectors, and consumer portal accounts"
      actions={
        <button type="button" onClick={() => setShowCreate((v) => !v)} className="utility-btn-primary">
          <Plus className="w-4 h-4" /> New User Account
        </button>
      }
    >
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      {showCreate && (
        <form onSubmit={handleCreate} className="utility-panel p-4 space-y-3">
          <h3 className="text-sm font-bold text-[#0B2D52] border-b border-slate-200 pb-2">Create User Account</h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Username *</label>
              <input required className="utility-input" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Email *</label>
              <input type="email" required className="utility-input" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Initial Password *</label>
              <input type="password" required minLength={8} className="utility-input" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">First Name</label>
              <input className="utility-input" value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Last Name</label>
              <input className="utility-input" value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">RBAC Role *</label>
              <select required className="utility-input" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                {assignableRoles.map((r) => (
                  <option key={r.id} value={r.id}>{r.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Organization (DISCOM)</label>
              <select className="utility-input" value={form.organization} onChange={(e) => setForm({ ...form, organization: e.target.value })}>
                <option value="">Global / None</option>
                {orgs.map((o) => (
                  <option key={o.id} value={o.id}>{o.code} - {o.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Employee Code</label>
              <input className="utility-input" value={form.employee_code} onChange={(e) => setForm({ ...form, employee_code: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setShowCreate(false)} className="utility-btn-secondary">Cancel</button>
            <button type="submit" className="utility-btn-primary">Save User</button>
          </div>
        </form>
      )}

      <FilterPanel onReset={() => { setSearch(""); setRoleFilter(""); }}>
        <div className="sm:col-span-2">
          <label className="block text-[11px] font-semibold text-slate-600 mb-1">Search Users</label>
          <SearchBar value={search} onChange={setSearch} placeholder="Username, email, or name..." />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-600 mb-1">Filter by Role</label>
          <select className="utility-input" value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)}>
            <option value="">All Roles</option>
            {roles.map((r) => (
              <option key={r.code} value={r.code}>{r.name}</option>
            ))}
          </select>
        </div>
      </FilterPanel>

      {loading ? (
        <LoadingState />
      ) : (
        <DataTable
          data={filtered}
          columns={[
            { key: "username", label: "Username" },
            { key: "email", label: "Email" },
            { key: "role_name", label: "Role" },
            { key: "organization_name", label: "DISCOM" },
            {
              key: "is_active",
              label: "Status",
              render: (r) => (
                <span className={`px-2 py-0.5 rounded text-[11px] font-semibold ${r.is_active ? "bg-teal-100 text-teal-800" : "bg-red-100 text-red-800"}`}>
                  {r.is_active ? "Active" : "Inactive"}
                </span>
              ),
            },
            {
              key: "actions",
              label: "Action",
              sortable: false,
              render: (r) =>
                r.id !== user?.id ? (
                  <button
                    type="button"
                    onClick={() => setConfirmToggle(r)}
                    className="inline-flex items-center gap-1 text-xs font-medium text-[#0F3A68] hover:underline"
                  >
                    {r.is_active ? <UserX className="w-3.5 h-3.5 text-red-600" /> : <UserCheck className="w-3.5 h-3.5 text-teal-600" />}
                    {r.is_active ? "Deactivate" : "Activate"}
                  </button>
                ) : (
                  <span className="text-slate-400">Current User</span>
                ),
            },
          ]}
        />
      )}

      <ConfirmationDialog
        open={Boolean(confirmToggle)}
        title="Confirm Account Status Change"
        message={`Are you sure you want to ${confirmToggle?.is_active ? "deactivate" : "activate"} account "${confirmToggle?.username}"?`}
        onConfirm={handleToggleActive}
        onCancel={() => setConfirmToggle(null)}
      />
    </DashboardLayout>
  );
}
