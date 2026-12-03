/** @page BillPredictionPage — ML regression monthly bill estimator with tariff slab breakdown. */
import React, { useEffect, useState } from "react";
import { Calculator } from "lucide-react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";
import PredictionResult from "../components/PredictionResult";
import { useAuth } from "../context/AuthContext";

export default function BillPredictionPage() {
  const { user } = useAuth();
  const [consumers, setConsumers] = useState([]);
  const [consumerId, setConsumerId] = useState("");
  const [billingMonth, setBillingMonth] = useState(new Date().getMonth() + 1);
  const [billingYear, setBillingYear] = useState(new Date().getFullYear());
  const [currentKwh, setCurrentKwh] = useState("");
  const [elapsedDays, setElapsedDays] = useState(15);
  const [tempC, setTempC] = useState(31);
  const [humidity, setHumidity] = useState(60);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    apiClient
      .get("/consumers/?page_size=200")
      .then((res) => {
        const list = res.data.results || res.data || [];
        setConsumers(list);
        if (list[0]) setConsumerId(String(list[0].id));
      })
      .catch(() => {});
  }, []);

  const handlePredict = async (e) => {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      const payload = {
        consumer_id: consumerId ? Number(consumerId) : undefined,
        billing_month: Number(billingMonth),
        billing_year: Number(billingYear),
        expected_temperature_c: Number(tempC),
        expected_humidity_pct: Number(humidity),
        save_estimate: true,
      };
      if (currentKwh !== "") {
        payload.current_consumption_kwh = Number(currentKwh);
        payload.elapsed_days = Number(elapsedDays);
      }
      const res = await apiClient.post("/ml/predict-bill/", payload);
      setResult(res.data);
    } catch (e2) {
      setErr(getApiErrorMessage(e2));
    } finally {
      setBusy(false);
    }
  };

  return (
    <DashboardLayout
      title="Monthly Electricity Bill Prediction (ML + Slab Tariff)"
      subtitle="Predict month-end electricity consumption via trained regression models and estimate itemized slab bills"
    >
      {err && <AlertPanel type="error" message={err} onClose={() => setErr("")} />}

      <form onSubmit={handlePredict} className="utility-panel p-5 space-y-4">
        <div className="text-sm font-bold text-[#0B2D52] border-b border-slate-200 pb-2">
          Prediction Parameters
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {user?.role_code !== "ELECTRICITY_CONSUMER" && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Select Consumer / Household</label>
              <select className="utility-input" value={consumerId} onChange={(e) => setConsumerId(e.target.value)}>
                {consumers.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.consumer_id} — {c.full_name} ({c.category})
                  </option>
                ))}
              </select>
            </div>
          )}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Billing Month</label>
            <select className="utility-input" value={billingMonth} onChange={(e) => setBillingMonth(e.target.value)}>
              {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
                <option key={m} value={m}>Month {m}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Billing Year</label>
            <input type="number" className="utility-input" value={billingYear} onChange={(e) => setBillingYear(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Current Consumption So Far (kWh, optional)</label>
            <input type="number" step="0.1" min="0" placeholder="Leave blank to use historical run-rate" className="utility-input" value={currentKwh} onChange={(e) => setCurrentKwh(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Elapsed Billing Days (if entered above)</label>
            <input type="number" min="1" max="31" className="utility-input" value={elapsedDays} onChange={(e) => setElapsedDays(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Expected Avg Temperature (°C)</label>
            <input type="number" step="0.5" className="utility-input" value={tempC} onChange={(e) => setTempC(e.target.value)} />
          </div>
        </div>
        <div className="flex justify-end">
          <button type="submit" disabled={busy} className="utility-btn-primary">
            <Calculator className="w-4 h-4" /> {busy ? "Running ML Prediction..." : "Predict Monthly Bill"}
          </button>
        </div>
      </form>

      <PredictionResult result={result} />
    </DashboardLayout>
  );
}
