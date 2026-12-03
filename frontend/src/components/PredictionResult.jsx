/** @component PredictionResult — Estimated monthly bill prediction card with non-official disclaimer and slab breakdown. */
import React from "react";
import { Calculator, Info } from "lucide-react";

export default function PredictionResult({ result }) {
  if (!result) return null;
  const bill = result.bill_estimate;

  return (
    <div className="bg-white border border-slate-300 rounded shadow-sm overflow-hidden">
      <div className="bg-[#0F3A68] text-white px-4 py-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Calculator className="w-4 h-4 text-amber-300" />
          <span className="text-sm font-bold">Estimated Monthly Bill Prediction</span>
        </div>
        <span className="text-[11px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-amber-400 text-[#0B2D52]">
          ESTIMATE ONLY — NON-OFFICIAL
        </span>
      </div>

      <div className="p-4 space-y-4">
        <div className="bg-amber-50 border border-amber-300 rounded p-3 flex items-start gap-2 text-xs text-amber-900">
          <Info className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
          <span>{result.disclaimer}</span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div className="border border-slate-200 rounded p-3 bg-slate-50">
            <div className="text-[11px] text-slate-500 uppercase font-semibold">Consumer</div>
            <div className="text-sm font-bold text-slate-900 mt-0.5">{result.consumer_id}</div>
            <div className="text-xs text-slate-600">{result.category}</div>
          </div>
          <div className="border border-slate-200 rounded p-3 bg-slate-50">
            <div className="text-[11px] text-slate-500 uppercase font-semibold">Predicted Usage</div>
            <div className="text-lg font-bold text-[#0F3A68] mt-0.5">{result.predicted_consumption_kwh} kWh</div>
            <div className="text-xs text-slate-600">Period: {result.billing_period}</div>
          </div>
          <div className="border border-slate-200 rounded p-3 bg-blue-50/70">
            <div className="text-[11px] text-slate-600 uppercase font-semibold">Estimated Total Bill</div>
            <div className="text-lg font-bold text-[#0B2D52] mt-0.5">Rs. {bill?.total_amount?.toFixed(2)}</div>
            <div className="text-xs text-slate-600">Model: {result.model_used?.algorithm}</div>
          </div>
          <div className="border border-slate-200 rounded p-3 bg-slate-50">
            <div className="text-[11px] text-slate-500 uppercase font-semibold">Vs. Previous Official Bill</div>
            <div className="text-sm font-bold text-slate-900 mt-0.5">
              {result.previous_official_bill_amount != null
                ? `Rs. ${result.previous_official_bill_amount.toFixed(2)}`
                : "No prior official bill"}
            </div>
            {result.change_vs_previous_bill_pct != null && (
              <div
                className={`text-xs font-semibold ${
                  result.change_vs_previous_bill_pct > 0 ? "text-red-700" : "text-teal-700"
                }`}
              >
                {result.change_vs_previous_bill_pct > 0 ? "+" : ""}
                {result.change_vs_previous_bill_pct}% projected change
              </div>
            )}
          </div>
        </div>

        {bill && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="border border-slate-200 rounded overflow-hidden">
              <div className="bg-slate-100 px-3 py-2 text-xs font-bold text-slate-700 border-b border-slate-200">
                Tariff Slab Breakdown ({bill.tariff_name})
              </div>
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
                  <tr>
                    <th className="px-3 py-1.5 text-left">Slab Range</th>
                    <th className="px-3 py-1.5 text-right">Units</th>
                    <th className="px-3 py-1.5 text-right">Rate</th>
                    <th className="px-3 py-1.5 text-right">Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(bill.slab_breakdown || []).map((s, idx) => (
                    <tr key={idx}>
                      <td className="px-3 py-1.5">{s.range}</td>
                      <td className="px-3 py-1.5 text-right">{s.units_kwh}</td>
                      <td className="px-3 py-1.5 text-right">Rs. {s.rate_per_kwh}</td>
                      <td className="px-3 py-1.5 text-right font-semibold">Rs. {s.amount.toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="border border-slate-200 rounded p-3 space-y-2 text-xs">
              <div className="font-bold text-slate-700 border-b border-slate-200 pb-1.5">
                Charge Component Summary
              </div>
              <div className="flex justify-between"><span>Energy Charges</span><span className="font-semibold">Rs. {bill.energy_charges.toFixed(2)}</span></div>
              <div className="flex justify-between"><span>Fixed Demand Charges</span><span className="font-semibold">Rs. {bill.fixed_charges.toFixed(2)}</span></div>
              <div className="flex justify-between"><span>Electricity Duty / Additional</span><span className="font-semibold">Rs. {bill.additional_charges.toFixed(2)}</span></div>
              <div className="flex justify-between text-teal-700"><span>Applicable Subsidy</span><span className="font-semibold">- Rs. {bill.subsidy_amount.toFixed(2)}</span></div>
              <div className="flex justify-between"><span>Tax ({bill.tax_percent}%)</span><span className="font-semibold">Rs. {bill.tax_amount.toFixed(2)}</span></div>
              <div className="flex justify-between border-t border-slate-300 pt-2 text-sm font-bold text-[#0B2D52]">
                <span>Estimated Payable Amount</span>
                <span>Rs. {bill.total_amount.toFixed(2)}</span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
