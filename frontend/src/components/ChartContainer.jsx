/** @component ChartContainer — Responsive Recharts wrapper card with institutional header. */
import React from "react";

export default function ChartContainer({ title, subtitle, rightSlot, heightClass = "h-72", children }) {
  return (
    <div className="bg-white border border-slate-300 rounded shadow-sm flex flex-col">
      <div className="bg-slate-50 border-b border-slate-200 px-4 py-3 flex items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-bold text-[#0B2D52]">{title}</h3>
          {subtitle && <p className="text-xs text-slate-500">{subtitle}</p>}
        </div>
        {rightSlot}
      </div>
      <div className={`p-4 w-full ${heightClass}`}>{children}</div>
    </div>
  );
}
