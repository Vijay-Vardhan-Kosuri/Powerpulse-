/** @component ConfirmationDialog — Accessible modal confirmation dialog for account/system actions. */
import React from "react";
import { AlertTriangle } from "lucide-react";

export default function ConfirmationDialog({
  open,
  title = "Confirm Action",
  message,
  confirmLabel = "Confirm",
  onConfirm,
  onCancel,
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
      <div className="bg-white border border-slate-300 rounded shadow-lg max-w-md w-full overflow-hidden">
        <div className="bg-slate-50 border-b border-slate-200 px-4 py-3 flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 text-amber-600" />
          <h3 className="text-sm font-bold text-[#0B2D52]">{title}</h3>
        </div>
        <div className="p-4 text-xs text-slate-700 leading-relaxed">{message}</div>
        <div className="bg-slate-50 border-t border-slate-200 px-4 py-3 flex justify-end gap-2">
          <button type="button" onClick={onCancel} className="utility-btn-secondary">
            Cancel
          </button>
          <button type="button" onClick={onConfirm} className="utility-btn-primary">
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
