/** @page RolesPage — Super Admin RBAC role and granular permission matrix editor. */
import React, { useEffect, useState } from "react";
import { Plus, ShieldCheck } from "lucide-react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";
import LoadingState from "../components/LoadingState";

export default function RolesPage() {
  const [roles, setRoles] = useState([]);
  const [allPerms, setAllPerms] = useState([]);
  const [selectedRole, setSelectedRole] = useState(null);
  const [selectedCodes, setSelectedCodes] = useState([]);
  const [newRole, setNewRole] = useState({ code: "", name: "", description: "" });
  const [showNew, setShowNew] = useState(false);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const loadData = async () => {
    setLoading(true);
    try {
      const [rRes, pRes] = await Promise.all([apiClient.get("/roles/"), apiClient.get("/permissions/")]);
      const rList = rRes.data.results || rRes.data || [];
      setRoles(rList);
      setAllPerms(pRes.data || []);
      if (rList.length > 0 && !selectedRole) {
        selectRole(rList[0]);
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

  const selectRole = (role) => {
    setSelectedRole(role);
    setSelectedCodes((role.permissions || []).map((p) => p.code));
  };

  const toggleCode = (code) => {
    setSelectedCodes((prev) => (prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code]));
  };

  const saveRolePerms = async () => {
    if (!selectedRole) return;
    setMsg("");
    setErr("");
    try {
      const res = await apiClient.patch(`/roles/${selectedRole.id}/`, { permission_codes: selectedCodes });
      setMsg(`Permissions updated for role "${res.data.name}".`);
      loadData();
      setSelectedRole(res.data);
    } catch (e) {
      setErr(getApiErrorMessage(e));
    }
  };

  const createCustomRole = async (e) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      const res = await apiClient.post("/roles/", { ...newRole, permission_codes: [] });
      setMsg(`Created custom role "${res.data.name}".`);
      setShowNew(false);
      setNewRole({ code: "", name: "", description: "" });
      loadData();
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
    }
  };

  const permsByModule = allPerms.reduce((acc, p) => {
    if (!acc[p.module]) acc[p.module] = [];
    acc[p.module].push(p);
    return acc;
  }, {});

  return (
    <DashboardLayout
      title="Role & Permission Management (RBAC)"
      subtitle="Configure role-based access control permissions across PowerPulse modules (Super Admin Authority)"
      actions={
        <button type="button" onClick={() => setShowNew((v) => !v)} className="utility-btn-primary">
          <Plus className="w-4 h-4" /> Create Custom Role
        </button>
      }
    >
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      {showNew && (
        <form onSubmit={createCustomRole} className="utility-panel p-4 space-y-3">
          <h3 className="text-sm font-bold text-[#0B2D52]">New Custom Application Role</h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <input required placeholder="Role Code (e.g. REGIONAL_AUDITOR)" className="utility-input" value={newRole.code} onChange={(e) => setNewRole({ ...newRole, code: e.target.value.toUpperCase() })} />
            <input required placeholder="Display Name" className="utility-input" value={newRole.name} onChange={(e) => setNewRole({ ...newRole, name: e.target.value })} />
            <input placeholder="Description" className="utility-input" value={newRole.description} onChange={(e) => setNewRole({ ...newRole, description: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowNew(false)} className="utility-btn-secondary">Cancel</button>
            <button type="submit" className="utility-btn-primary">Create Role</button>
          </div>
        </form>
      )}

      {loading ? (
        <LoadingState />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-4 utility-panel divide-y divide-slate-200">
            <div className="utility-panel-header text-xs font-bold uppercase text-[#0B2D52]">Application Roles</div>
            {roles.map((r) => (
              <button
                key={r.id}
                type="button"
                onClick={() => selectRole(r)}
                className={`w-full text-left px-4 py-3 hover:bg-slate-50 flex items-center justify-between ${
                  selectedRole?.id === r.id ? "bg-blue-50 border-l-4 border-l-[#0284C7]" : ""
                }`}
              >
                <div>
                  <div className="text-xs font-bold text-slate-900">{r.name}</div>
                  <div className="text-[11px] text-slate-500">{r.code} • {r.user_count} users</div>
                </div>
                <ShieldCheck className="w-4 h-4 text-[#0F3A68]" />
              </button>
            ))}
          </div>

          <div className="lg:col-span-8 utility-panel">
            <div className="utility-panel-header">
              <div>
                <div className="text-sm font-bold text-[#0B2D52]">{selectedRole?.name} Permissions</div>
                <div className="text-xs text-slate-500">{selectedRole?.description}</div>
              </div>
              {selectedRole?.code !== "SUPER_ADMIN" && (
                <button type="button" onClick={saveRolePerms} className="utility-btn-primary">
                  Save Permissions
                </button>
              )}
            </div>
            <div className="p-4 space-y-4">
              {selectedRole?.code === "SUPER_ADMIN" && (
                <AlertPanel type="info" message="Super Admin holds unrestricted global permission across all modules." />
              )}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {Object.entries(permsByModule).map(([mod, perms]) => (
                  <div key={mod} className="border border-slate-200 rounded p-3 bg-slate-50/50">
                    <div className="text-xs font-bold text-[#0B2D52] mb-2 border-b border-slate-200 pb-1">{mod}</div>
                    <div className="space-y-1.5">
                      {perms.map((p) => (
                        <label key={p.code} className="flex items-start gap-2 text-xs cursor-pointer">
                          <input
                            type="checkbox"
                            disabled={selectedRole?.code === "SUPER_ADMIN"}
                            checked={selectedRole?.code === "SUPER_ADMIN" || selectedCodes.includes(p.code)}
                            onChange={() => toggleCode(p.code)}
                            className="mt-0.5 rounded border-slate-300"
                          />
                          <div>
                            <div className="font-medium text-slate-800">{p.name}</div>
                            <div className="text-[10px] text-slate-500">{p.code}</div>
                          </div>
                        </label>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
