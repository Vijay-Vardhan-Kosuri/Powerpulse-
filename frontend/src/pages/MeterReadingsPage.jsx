/** @page MeterReadingsPage — Physical meter reading submission and audit log. */
import React, { useEffect, useState } from "react";
import { Gauge } from "lucide-react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";
import DataTable from "../components/DataTable";
import LoadingState from "../components/LoadingState";

export default function MeterReadingsPage() {
  const [readings, setReadings] = useState([]);
  const [consumers, setConsumers] = useState([]);
  const [form, setForm] = useState({
    consumer: "",
    meter: "",
    reading_date: new Date().toISOString().slice(0, 10),
    previous_reading_kwh: 0,
    current_reading_kwh: "",
    remarks: "",
  });
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const loadData = async () => {
    setLoading(true);
    try {
      const [rRes, cRes] = await Promise.all([
        apiClient.get("/meter-readings/?page_size=100"),
        apiClient.get("/consumers/?page_size=200"),
      ]);
      setReadings(rRes.data.results || rRes.data || []);
      const cList = cRes.data.results || cRes.data || [];
      setConsumers(cList);
      if (cList[0] && !form.consumer) {
        setForm((f) => ({
          ...f,
          consumer: String(cList[0].id),
          meter: cList[0].meters?.[0]?.id ? String(cList[0].meters[0].id) : "",
        }));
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

  const handleConsumerChange = (cid) => {
    const found = consumers.find((c) => String(c.id) === String(cid));
    setForm({
      ...form,
      consumer: cid,
      meter: found?.meters?.[0]?.id ? String(found.meters[0].id) : "",
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErr("");
    setMsg("");
    try {
      await apiClient.post("/meter-readings/", {
        consumer: Number(form.consumer),
        meter: Number(form.meter),
        reading_date: form.reading_date,
        previous_reading_kwh: Number(form.previous_reading_kwh),
        current_reading_kwh: Number(form.current_reading_kwh),
        remarks: form.remarks,
      });
      setMsg("Meter reading recorded and consumption ledger updated.");
      setForm({ ...form, current_reading_kwh: "", remarks: "" });
      loadData();
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
    }
  };

  return (
    <DashboardLayout
      title="Physical Meter Reading Entry & Log"
      subtitle="Upload verified field meter readings for assigned consumers"
    >
      {msg && <AlertPanel type="success" message={msg} onClose={() => setMsg("")} />}
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      <form onSubmit={handleSubmit} className="utility-panel p-4 space-y-3">
        <div className="flex items-center gap-2 text-sm font-bold text-[#0B2D52]">
          <Gauge className="w-4 h-4 text-[#0284C7]" /> Record Meter Reading
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Consumer</label>
            <select className="utility-input" value={form.consumer} onChange={(e) => handleConsumerChange(e.target.value)}>
              {consumers.map((c) => <option key={c.id} value={c.id}>{c.consumer_id} — {c.full_name}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Reading Date</label>
            <input type="date" required className="utility-input" value={form.reading_date} onChange={(e) => setForm({ ...form, reading_date: e.target.value })} />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Previous Reading (kWh)</label>
            <input type="number" step="0.1" min="0" required className="utility-input" value={form.previous_reading_kwh} onChange={(e) => setForm({ ...form, previous_reading_kwh: e.target.value })} />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Current Reading (kWh)</label>
            <input type="number" step="0.1" min="0" required className="utility-input" value={form.current_reading_kwh} onChange={(e) => setForm({ ...form, current_reading_kwh: e.target.value })} />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">Remarks</label>
            <input className="utility-input" value={form.remarks} onChange={(e) => setForm({ ...form, remarks: e.target.value })} placeholder="Seal condition / meter check notes" />
          </div>
        </div>
        <div className="flex justify-end">
          <button type="submit" className="utility-btn-primary">Submit Meter Reading</button>
        </div>
      </form>

      {loading ? <LoadingState /> : (
        <DataTable
          data={readings}
          columns={[
            { key: "consumer_code", label: "Consumer ID" },
            { key: "meter_code", label: "Meter ID" },
            { key: "reading_date", label: "Date" },
            { key: "previous_reading_kwh", label: "Prev (kWh)" },
            { key: "current_reading_kwh", label: "Curr (kWh)" },
            { key: "units_consumed", label: "Units Consumed" },
            { key: "reading_source", label: "Source" },
            { key: "recorded_by_name", label: "Recorded By" },
          ]}
        />
      )}
    </DashboardLayout>
  );
}
