import React from "react";

const TONE_MAP = {
  SUCCESS: "bg-teal-100 text-teal-800 border-teal-300",
  WARNING: "bg-amber-100 text-amber-800 border-amber-300",
  CRITICAL: "bg-red-100 text-red-800 border-red-300",
  INFO: "bg-blue-100 text-blue-800 border-blue-300",
  NEUTRAL: "bg-slate-100 text-slate-700 border-slate-300",
};

export default function StatusBadge({ label, tone = "NEUTRAL" }) {
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded border text-[10px] font-bold uppercase ${TONE_MAP[tone] || TONE_MAP.NEUTRAL}`}>
      {label}
    </span>
  );
}
