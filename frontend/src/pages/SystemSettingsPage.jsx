/** @page SystemSettingsPage — Super Admin global forecasting and anomaly threshold configuration. */
import React, { useEffect, useState } from "react";
import { Save } from "lucide-react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";
import LoadingState from "../components/LoadingState";

export default function SystemSettingsPage() {
  const [configs, setConfigs] = useState([]);
  const [drafts, setDrafts] = useState({});
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const loadConfigs = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get("/system-settings/");
      const list = res.data.results || res.data || [];
      setConfigs(list);
      const map = {};
      list.forEach((c) => {
        map[c.id] = JSON.stringify(c.value);
      });
      setDrafts(map);
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadConfigs();
  }, []);

  const saveConfig = async (cfg) => {
    setErr("");
    setMsg("");
    try {
      const parsed = JSON.parse(drafts[cfg.id]);
      await apiClient.patch(`/system-settings/${cfg.id}/`, { value: parsed });
      setMsg(`Saved configuration "${cfg.key}".`);
      loadConfigs();
    } catch (e) {
      setErr(e instanceof SyntaxError ? "Invalid JSON value." : getApiErrorMessage(e));
    }
  };

  return (
    <DashboardLayout title="Global System & ML Settings" subtitle="Configure forecasting horizons, anomaly thresholds, and portal parameters (Super Admin only)">
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      {loading ? <LoadingState /> : (
        <div className="space-y-3">
          {configs.map((c) => (
            <div key={c.id} className="utility-panel p-4 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-sm font-bold text-[#0B2D52]">{c.key}</div>
                  <div className="text-xs text-slate-500">{c.description}</div>
                </div>
                <button type="button" onClick={() => saveConfig(c)} className="utility-btn-primary py-1.5 text-xs">
                  <Save className="w-3.5 h-3.5" /> Save Setting
                </button>
              </div>
              <input
                className="utility-input font-mono text-xs"
                value={drafts[c.id] || ""}
                onChange={(e) => setDrafts({ ...drafts, [c.id]: e.target.value })}
              />
            </div>
          ))}
        </div>
      )}
    </DashboardLayout>
  );
}
