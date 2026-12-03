/** @page ProfilePage — User profile editor and password update workflow. */
import React, { useState } from "react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";
import { useAuth } from "../context/AuthContext";

export default function ProfilePage() {
  const { user, refreshProfile } = useAuth();
  const [profile, setProfile] = useState({
    first_name: user?.first_name || "",
    last_name: user?.last_name || "",
    email: user?.email || "",
    phone: user?.phone || "",
    department: user?.department || "",
  });
  const [pwd, setPwd] = useState({ current_password: "", new_password: "" });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const saveProfile = async (e) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      await apiClient.patch("/auth/profile/", profile);
      await refreshProfile();
      setMsg("Profile updated successfully.");
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
    }
  };

  const changePassword = async (e) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      const res = await apiClient.post("/auth/change-password/", pwd);
      setMsg(res.data.message);
      setPwd({ current_password: "", new_password: "" });
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
    }
  };

  return (
    <DashboardLayout title="My Profile & Security" subtitle={`Account: ${user?.username} (${user?.role_name})`}>
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <form onSubmit={saveProfile} className="utility-panel p-5 space-y-3">
          <h2 className="text-sm font-bold text-[#0B2D52] border-b border-slate-200 pb-2">Account Details</h2>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">First Name</label>
              <input className="utility-input" value={profile.first_name} onChange={(e) => setProfile({ ...profile, first_name: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Last Name</label>
              <input className="utility-input" value={profile.last_name} onChange={(e) => setProfile({ ...profile, last_name: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
            <input type="email" className="utility-input" value={profile.email} onChange={(e) => setProfile({ ...profile, email: e.target.value })} />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Phone</label>
            <input className="utility-input" value={profile.phone} onChange={(e) => setProfile({ ...profile, phone: e.target.value })} />
          </div>
          <div className="pt-2">
            <button type="submit" className="utility-btn-primary">Update Profile</button>
          </div>
        </form>

        <form onSubmit={changePassword} className="utility-panel p-5 space-y-3">
          <h2 className="text-sm font-bold text-[#0B2D52] border-b border-slate-200 pb-2">Change Password</h2>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Current Password</label>
            <input type="password" required className="utility-input" value={pwd.current_password} onChange={(e) => setPwd({ ...pwd, current_password: e.target.value })} />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">New Password (min 8 chars)</label>
            <input type="password" required minLength={8} className="utility-input" value={pwd.new_password} onChange={(e) => setPwd({ ...pwd, new_password: e.target.value })} />
          </div>
          <div className="pt-2">
            <button type="submit" className="utility-btn-primary">Change Password</button>
          </div>
        </form>
      </div>
    </DashboardLayout>
  );
}
