/** @component EmptyState — Structured empty-dataset placeholder card. */
import React from "react";
import { Inbox } from "lucide-react";

export default function EmptyState({ title = "No records available", description = "No matching records were found in your authorized scope.", action }) {
  return (
    <div className="bg-white border border-slate-300 rounded p-8 text-center flex flex-col items-center justify-center gap-2">
      <div className="p-3 rounded-full bg-slate-100 border border-slate-200 text-slate-500">
        <Inbox className="w-6 h-6" />
      </div>
      <h3 className="text-sm font-bold text-slate-800">{title}</h3>
      <p className="text-xs text-slate-500 max-w-md">{description}</p>
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}
