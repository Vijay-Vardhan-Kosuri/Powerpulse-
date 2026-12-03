/** @component DateRangePicker — Start/end date range selector for analytics filtering. */
import React from "react";

export default function DateRangePicker({ startDate, endDate, onStartChange, onEndChange }) {
  return (
    <div className="grid grid-cols-2 gap-2">
      <div>
        <label className="block text-[11px] font-semibold text-slate-600 mb-1">From Date</label>
        <input
          type="date"
          value={startDate || ""}
          onChange={(e) => onStartChange(e.target.value)}
          className="utility-input"
        />
      </div>
      <div>
        <label className="block text-[11px] font-semibold text-slate-600 mb-1">To Date</label>
        <input
          type="date"
          value={endDate || ""}
          onChange={(e) => onEndChange(e.target.value)}
          className="utility-input"
        />
      </div>
    </div>
  );
}
