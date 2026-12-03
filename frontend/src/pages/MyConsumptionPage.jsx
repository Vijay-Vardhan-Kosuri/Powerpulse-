/** @page MyConsumptionPage — Consumer personal consumption history and self-reading submission. */
import React, { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";
import DataTable from "../components/DataTable";
import LoadingState from "../components/LoadingState";

export default function MyConsumptionPage() {
  const [records, setRecords] = useState([]);
  const [profile, setProfile] = useState(null);
  const [readingDate, setReadingDate] = useState(new Date().toISOString().slice(0, 10));
  const [kwh, setKwh] = useState("");
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const loadMyData = async () => {
    setLoading(true);
    try {
      const [pRes, rRes] = await Promise.all([
        apiClient.get("/consumers/my_profile/"),
        apiClient.get("/consumption-records/?page_size=200"),
      ]);
      setProfile(pRes.data);
      setRecords(rRes.data.results || rRes.data || []);
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMyData();
  }, []);

  const submitPersonalReading = async (e) => {
    e.preventDefault();
    if (!profile?.id || !profile?.meters?.[0]?.id) {
      setErr("No active meter linked to your consumer profile.");
      return;
    }
    setErr("");
    setMsg("");
    try {
      await apiClient.post("/consumption-records/", {
        consumer: profile.id,
        meter: profile.meters[0].id,
        reading_date: readingDate,
        consumption_kwh: Number(kwh),
      });
      setMsg("Personal consumption record saved.");
      setKwh("");
      loadMyData();
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
    }
  };

  return (
    <DashboardLayout
      title="My Electricity Consumption History"
      subtitle={profile ? `Consumer ID: ${profile.consumer_id} • Meter: ${profile.meters?.[0]?.meter_id || "N/A"}` : "Personal usage ledger"}
    >
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      {profile && (
        <form onSubmit={submitPersonalReading} className="utility-panel p-4 flex flex-wrap items-end gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Reading Date</label>
            <input type="date" required className="utility-input" value={readingDate} onChange={(e) => setReadingDate(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Daily Consumption (kWh)</label>
            <input type="number" step="0.01" min="0" required className="utility-input" value={kwh} onChange={(e) => setKwh(e.target.value)} placeholder="e.g. 9.4" />
          </div>
          <button type="submit" className="utility-btn-primary">
            <Plus className="w-4 h-4" /> Log Personal Usage
          </button>
        </form>
      )}

      {loading ? <LoadingState /> : (
        <DataTable
          data={records}
          columns={[
            { key: "reading_date", label: "Date" },
            { key: "reading_time", label: "Time" },
            { key: "consumption_kwh", label: "Consumption (kWh)" },
            { key: "tariff_rate", label: "Tariff (Rs./kWh)" },
            { key: "estimated_cost", label: "Est. Cost (Rs.)" },
            { key: "temperature_c", label: "Temp (°C)" },
            { key: "data_quality_flag", label: "Quality" },
          ]}
        />
      )}
    </DashboardLayout>
  );
}
