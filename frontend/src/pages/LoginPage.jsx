/** @page LoginPage — Utility portal login, consumer self-registration, and password recovery. */
import React, { useEffect, useState } from "react";
import { KeyRound, Lock, ShieldCheck, UserPlus, Zap } from "lucide-react";
import { useNavigate } from "react-router-dom";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import { useAuth } from "../context/AuthContext";

const DEMO_ROLES = [
  { label: "DISCOM Admin", user: "discom_admin", pass: "Discom@2026" },
  { label: "Data Scientist", user: "data_scientist", pass: "Analyst@2026" },
  { label: "Grid Engineer", user: "grid_engineer", pass: "Engineer@2026" },
  { label: "Billing Officer", user: "billing_officer", pass: "Billing@2026" },
  { label: "Field Inspector", user: "field_inspector", pass: "Inspector@2026" },
  { label: "Consumer", user: "consumer_demo", pass: "Consumer@2026" },
];

export default function LoginPage() {
  const { user, login, registerConsumer, loading, sessionExpiredMsg } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState("login"); // login | register | forgot | reset
  const [orgs, setOrgs] = useState([]);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  // Login form
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  // Register form (strictly Electricity Consumer)
  const [regForm, setRegForm] = useState({
    username: "",
    email: "",
    password: "",
    first_name: "",
    last_name: "",
    phone: "",
    organization_id: "",
    consumer_id: "",
    household_type: "2BHK",
    district: "",
    address: "",
  });

  // Forgot / Reset form
  const [forgotEmail, setForgotEmail] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");

  useEffect(() => {
    if (user) {
      navigate("/dashboard", { replace: true });
    }
  }, [user, navigate]);

  useEffect(() => {
    apiClient
      .get("/auth/public-organizations/")
      .then((res) => {
        setOrgs(res.data || []);
        if (res.data?.length > 0) {
          setRegForm((prev) => ({ ...prev, organization_id: String(res.data[0].id) }));
        }
      })
      .catch(() => {});
  }, []);

  const handleLogin = async (e) => {
    e.preventDefault();
    setError("");
    setInfo("");
    try {
      await login(username, password);
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(getApiErrorMessage(err, "Invalid credentials. Please verify username and password."));
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setError("");
    setInfo("");
    try {
      await registerConsumer({
        ...regForm,
        organization_id: Number(regForm.organization_id),
      });
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(getApiErrorMessage(err, "Registration failed. Please check all required fields."));
    }
  };

  const handleForgot = async (e) => {
    e.preventDefault();
    setError("");
    setInfo("");
    try {
      const res = await apiClient.post("/auth/forgot-password/", { email: forgotEmail });
      setInfo(
        res.data.reset_token_preview
          ? `${res.data.message} Local Demo Token: ${res.data.reset_token_preview}`
          : res.data.message
      );
      if (res.data.reset_token_preview) {
        setResetToken(res.data.reset_token_preview);
      }
      setMode("reset");
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  const handleReset = async (e) => {
    e.preventDefault();
    setError("");
    setInfo("");
    try {
      const res = await apiClient.post("/auth/reset-password/", {
        token: resetToken,
        new_password: newPassword,
      });
      setInfo(res.data.message);
      setMode("login");
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-100">
      {/* Utility Masthead inspired by SPDCL BillDesk */}
      <header className="bg-[#0B2D52] text-white border-b-4 border-[#0284C7]">
        <div className="max-w-6xl mx-auto px-4 py-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded border-2 border-sky-300 bg-[#0F3A68] flex items-center justify-center">
              <Zap className="w-6 h-6 text-amber-300" />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight">PowerPulse Utility Portal</h1>
              <p className="text-xs text-sky-200">
                Electricity Consumption Analytics, Bill Estimation &amp; Power Demand Intelligence System
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 text-xs bg-[#0F3A68] border border-sky-500/40 px-3 py-1.5 rounded">
            <ShieldCheck className="w-4 h-4 text-teal-300" />
            <span>JWT Secured RBAC Gateway</span>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 py-8 grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Informational Service Notice Column */}
        <div className="lg:col-span-5 space-y-4">
          <div className="utility-panel overflow-hidden">
            <div className="bg-[#0F3A68] text-white px-4 py-2.5 text-xs font-bold uppercase tracking-wider">
              Utility Services &amp; Intelligence Capabilities
            </div>
            <div className="p-4 space-y-3 text-xs text-slate-700 leading-relaxed">
              <p>
                Welcome to the <strong>PowerPulse</strong> Electricity Distribution &amp; Consumer Intelligence Portal.
                Authorized personnel and electricity consumers can securely access real-time analytics, tariff
                bill estimation, anomaly alerts, and demand forecasts.
              </p>
              <ul className="space-y-2 border-t border-slate-200 pt-3">
                <li className="flex items-start gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#0284C7] mt-1.5 shrink-0" />
                  <span><strong>Consumers:</strong> Monitor daily/monthly kWh usage, estimate slab-based bills, compare household efficiency, and view energy-saving advice.</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#0284C7] mt-1.5 shrink-0" />
                  <span><strong>DISCOM &amp; Grid Operations:</strong> Monitor area load trends, forecast 1-to-30 day peak demand, and track field inspections.</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#0284C7] mt-1.5 shrink-0" />
                  <span><strong>Data Science &amp; ML:</strong> Ingest CSV/Excel datasets, run EDA, train regression &amp; time-series models, detect anomalies, and cluster households.</span>
                </li>
              </ul>
            </div>
          </div>

          <div className="utility-panel overflow-hidden">
            <div className="bg-slate-100 border-b border-slate-200 px-4 py-2 text-xs font-bold text-[#0B2D52]">
              Academic Demo Quick-Fill (Non-SuperAdmin Roles)
            </div>
            <div className="p-3 grid grid-cols-2 gap-2">
              {DEMO_ROLES.map((d) => (
                <button
                  key={d.user}
                  type="button"
                  onClick={() => {
                    setMode("login");
                    setUsername(d.user);
                    setPassword(d.pass);
                    setError("");
                  }}
                  className="text-left px-2.5 py-2 rounded border border-slate-300 bg-slate-50 hover:bg-blue-50 hover:border-blue-400 transition-colors"
                >
                  <div className="text-[11px] font-bold text-[#0B2D52]">{d.label}</div>
                  <div className="text-[10px] text-slate-500">{d.user}</div>
                </button>
              ))}
            </div>
            <div className="px-3 pb-2.5 text-[10px] text-slate-500">
              Note: Super Admin is provisioned exclusively via CLI bootstrap and has no public registration.
            </div>
          </div>
        </div>

        {/* Right Authentication Form Card */}
        <div className="lg:col-span-7">
          <div className="utility-panel overflow-hidden">
            <div className="bg-slate-50 border-b border-slate-300 px-4 py-2 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => { setMode("login"); setError(""); }}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-semibold ${
                  mode === "login" ? "bg-[#0F3A68] text-white" : "text-slate-700 hover:bg-slate-200"
                }`}
              >
                <Lock className="w-3.5 h-3.5" /> Portal Sign In
              </button>
              <button
                type="button"
                onClick={() => { setMode("register"); setError(""); }}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-semibold ${
                  mode === "register" ? "bg-[#0F3A68] text-white" : "text-slate-700 hover:bg-slate-200"
                }`}
              >
                <UserPlus className="w-3.5 h-3.5" /> Consumer Registration
              </button>
              <button
                type="button"
                onClick={() => { setMode("forgot"); setError(""); }}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-semibold ${
                  mode === "forgot" || mode === "reset" ? "bg-[#0F3A68] text-white" : "text-slate-700 hover:bg-slate-200"
                }`}
              >
                <KeyRound className="w-3.5 h-3.5" /> Password Recovery
              </button>
            </div>

            <div className="p-6 space-y-4">
              {sessionExpiredMsg && <AlertPanel type="warning" message={sessionExpiredMsg} />}
              {error && <AlertPanel type="error" message={error} onClose={() => setError("")} />}
              {info && <AlertPanel type="success" message={info} onClose={() => setInfo("")} />}

              {mode === "login" && (
                <form onSubmit={handleLogin} className="space-y-4">
                  <div>
                    <h2 className="text-base font-bold text-[#0B2D52]">Authorized Portal Login</h2>
                    <p className="text-xs text-slate-500">Enter your username or registered email and password.</p>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Username or Email</label>
                    <input
                      type="text"
                      required
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                      placeholder="e.g. consumer_demo or superadmin"
                      className="utility-input"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Password</label>
                    <input
                      type="password"
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Enter password"
                      className="utility-input"
                    />
                  </div>
                  <div className="flex items-center justify-between pt-1">
                    <button
                      type="button"
                      onClick={() => setMode("forgot")}
                      className="text-xs text-[#0284C7] hover:underline font-medium"
                    >
                      Forgot Password?
                    </button>
                    <button type="submit" disabled={loading} className="utility-btn-primary">
                      {loading ? "Signing In..." : "Sign In to Portal"}
                    </button>
                  </div>
                </form>
              )}

              {mode === "register" && (
                <form onSubmit={handleRegister} className="space-y-3">
                  <div>
                    <h2 className="text-base font-bold text-[#0B2D52]">Electricity Consumer Self-Registration</h2>
                    <p className="text-xs text-slate-500">
                      Creates a protected Electricity Consumer account linked to your DISCOM service.
                    </p>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Username *</label>
                      <input
                        type="text"
                        required
                        value={regForm.username}
                        onChange={(e) => setRegForm({ ...regForm, username: e.target.value })}
                        className="utility-input"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Email *</label>
                      <input
                        type="email"
                        required
                        value={regForm.email}
                        onChange={(e) => setRegForm({ ...regForm, email: e.target.value })}
                        className="utility-input"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">First Name *</label>
                      <input
                        type="text"
                        required
                        value={regForm.first_name}
                        onChange={(e) => setRegForm({ ...regForm, first_name: e.target.value })}
                        className="utility-input"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Last Name</label>
                      <input
                        type="text"
                        value={regForm.last_name}
                        onChange={(e) => setRegForm({ ...regForm, last_name: e.target.value })}
                        className="utility-input"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Distribution Company (DISCOM) *</label>
                      <select
                        required
                        value={regForm.organization_id}
                        onChange={(e) => setRegForm({ ...regForm, organization_id: e.target.value })}
                        className="utility-input"
                      >
                        {orgs.map((o) => (
                          <option key={o.id} value={o.id}>
                            {o.code} - {o.name}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Existing Service/Consumer No. (Optional)</label>
                      <input
                        type="text"
                        value={regForm.consumer_id}
                        onChange={(e) => setRegForm({ ...regForm, consumer_id: e.target.value })}
                        placeholder="Auto-assigned if blank"
                        className="utility-input"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Household Type</label>
                      <select
                        value={regForm.household_type}
                        onChange={(e) => setRegForm({ ...regForm, household_type: e.target.value })}
                        className="utility-input"
                      >
                        <option value="1BHK">1BHK</option>
                        <option value="2BHK">2BHK</option>
                        <option value="3BHK">3BHK</option>
                        <option value="INDEPENDENT_HOUSE">Independent House</option>
                        <option value="APARTMENT">Apartment</option>
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Password (min 8 chars) *</label>
                      <input
                        type="password"
                        required
                        minLength={8}
                        value={regForm.password}
                        onChange={(e) => setRegForm({ ...regForm, password: e.target.value })}
                        className="utility-input"
                      />
                    </div>
                  </div>
                  <div className="pt-2 flex justify-end">
                    <button type="submit" disabled={loading} className="utility-btn-primary">
                      {loading ? "Registering..." : "Create Consumer Account"}
                    </button>
                  </div>
                </form>
              )}

              {mode === "forgot" && (
                <form onSubmit={handleForgot} className="space-y-4">
                  <h2 className="text-base font-bold text-[#0B2D52]">Forgot Password</h2>
                  <p className="text-xs text-slate-500">Enter your registered account email to request a password reset token.</p>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Registered Email</label>
                    <input
                      type="email"
                      required
                      value={forgotEmail}
                      onChange={(e) => setForgotEmail(e.target.value)}
                      className="utility-input"
                    />
                  </div>
                  <div className="flex justify-between items-center">
                    <button type="button" onClick={() => setMode("reset")} className="text-xs text-[#0284C7] hover:underline">
                      Already have a token?
                    </button>
                    <button type="submit" className="utility-btn-primary">Generate Reset Token</button>
                  </div>
                </form>
              )}

              {mode === "reset" && (
                <form onSubmit={handleReset} className="space-y-4">
                  <h2 className="text-base font-bold text-[#0B2D52]">Reset Account Password</h2>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Reset Token</label>
                    <input
                      type="text"
                      required
                      value={resetToken}
                      onChange={(e) => setResetToken(e.target.value)}
                      className="utility-input"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">New Password (min 8 chars)</label>
                    <input
                      type="password"
                      required
                      minLength={8}
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      className="utility-input"
                    />
                  </div>
                  <div className="flex justify-end">
                    <button type="submit" className="utility-btn-primary">Reset Password</button>
                  </div>
                </form>
              )}
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
