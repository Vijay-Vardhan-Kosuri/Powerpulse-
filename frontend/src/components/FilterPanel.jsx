/** @component FilterPanel — Structured multi-column filter panel with reset support. */
import React from "react";
import { Filter } from "lucide-react";

export default function FilterPanel({ title = "Filter Records", children, onReset }) {
  return (
    <div className="bg-white border border-slate-300 rounded shadow-sm p-3.5">
      <div className="flex items-center justify-between mb-2.5">
        <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#0B2D52]">
          <Filter className="w-3.5 h-3.5 text-[#0284C7]" />
          <span>{title}</span>
        </div>
        {onReset && (
          <button
            type="button"
            onClick={onReset}
            className="text-xs font-medium text-[#0284C7] hover:underline"
          >
            Reset Filters
          </button>
        )}
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 items-end">{children}</div>
    </div>
  );
}
