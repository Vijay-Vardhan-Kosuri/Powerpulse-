/** @component AlertPanel — Accessible status alert banner for info, warning, success, and errors. */
import React from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, Info } from "lucide-react";

const STYLES = {
  info: { wrap: "bg-blue-50 border-blue-300 text-blue-900", Icon: Info },
  success: { wrap: "bg-teal-50 border-teal-300 text-teal-900", Icon: CheckCircle2 },
  warning: { wrap: "bg-amber-50 border-amber-300 text-amber-900", Icon: AlertTriangle },
  error: { wrap: "bg-red-50 border-red-300 text-red-900", Icon: AlertCircle },
};

export default function AlertPanel({ type = "info", title, message, onClose }) {
  if (!message && !title) return null;
  const { wrap, Icon } = STYLES[type] || STYLES.info;
  return (
    <div className={`border rounded p-3.5 flex items-start justify-between gap-3 text-xs ${wrap}`}>
      <div className="flex items-start gap-2.5">
        <Icon className="w-4 h-4 shrink-0 mt-0.5" />
        <div>
          {title && <div className="font-bold">{title}</div>}
          {message && <div className="mt-0.5">{message}</div>}
        </div>
      </div>
      {onClose && (
        <button type="button" onClick={onClose} className="font-bold opacity-70 hover:opacity-100">
          ×
        </button>
      )}
    </div>
  );
}
