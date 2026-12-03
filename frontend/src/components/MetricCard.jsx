/** @component MetricCard — Utility KPI summary card with accent bar, Lucide icon, and unit display. */
import React from "react";

const TONE_CLASSES = {
  navy: "border-t-4 border-t-[#0B2D52]",
  blue: "border-t-4 border-t-[#0284C7]",
  teal: "border-t-4 border-t-teal-600",
  amber: "border-t-4 border-t-amber-600",
  red: "border-t-4 border-t-red-600",
};

export default function MetricCard({ title, value, unit, subtitle, icon: Icon, tone = "navy", badge }) {
  return (
    <div className={`bg-white border border-slate-300 rounded shadow-sm p-4 ${TONE_CLASSES[tone] || TONE_CLASSES.navy}`}>
      <div className="flex items-start justify-between gap-2">
        <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">{title}</div>
        {Icon && (
          <div className="p-1.5 rounded bg-slate-100 border border-slate-200 text-[#0F3A68]">
            <Icon className="w-4 h-4" />
          </div>
        )}
      </div>
      <div className="mt-2 flex items-baseline gap-1.5">
        <span className="text-2xl font-bold text-slate-900 tabular-nums">{value}</span>
        {unit && <span className="text-xs font-medium text-slate-500">{unit}</span>}
      </div>
      <div className="mt-1.5 flex items-center justify-between gap-2">
        {subtitle && <span className="text-xs text-slate-500 truncate">{subtitle}</span>}
        {badge && (
          <span className="text-[11px] font-semibold px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">
            {badge}
          </span>
        )}
      </div>
    </div>
  );
}
