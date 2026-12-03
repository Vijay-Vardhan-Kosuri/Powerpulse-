/** @component NotificationPanel — Alert inbox component with severity pills and mark-read actions. */
import React from "react";
import { Bell, CheckCheck } from "lucide-react";

const SEV_BADGE = {
  CRITICAL: "bg-red-100 text-red-800 border-red-300",
  WARNING: "bg-amber-100 text-amber-800 border-amber-300",
  INFO: "bg-blue-100 text-blue-800 border-blue-300",
};

export default function NotificationPanel({ notifications = [], onMarkRead, onMarkAllRead }) {
  return (
    <div className="utility-panel">
      <div className="utility-panel-header">
        <div className="flex items-center gap-2 text-sm font-bold text-[#0B2D52]">
          <Bell className="w-4 h-4 text-[#0284C7]" />
          <span>System &amp; Consumption Alerts</span>
        </div>
        {onMarkAllRead && notifications.some((n) => !n.is_read) && (
          <button
            type="button"
            onClick={onMarkAllRead}
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#0284C7] hover:underline"
          >
            <CheckCheck className="w-3.5 h-3.5" />
            Mark All Read
          </button>
        )}
      </div>

      <div className="divide-y divide-slate-200">
        {notifications.length === 0 ? (
          <div className="p-6 text-center text-xs text-slate-500">No notifications in your inbox.</div>
        ) : (
          notifications.map((n) => (
            <div
              key={n.id}
              className={`p-3.5 flex items-start justify-between gap-3 ${
                n.is_read ? "bg-white" : "bg-blue-50/50"
              }`}
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`text-[10px] font-bold px-1.5 py-0.5 rounded border ${
                      SEV_BADGE[n.severity] || SEV_BADGE.INFO
                    }`}
                  >
                    {n.severity}
                  </span>
                  <span className="text-xs font-bold text-slate-900">{n.title}</span>
                  {!n.is_read && (
                    <span className="w-2 h-2 rounded-full bg-[#0284C7]" title="Unread" />
                  )}
                </div>
                <p className="text-xs text-slate-600">{n.message}</p>
                <div className="text-[11px] text-slate-400">
                  {new Date(n.created_at).toLocaleString()} • {n.notification_type}
                </div>
              </div>
              {!n.is_read && onMarkRead && (
                <button
                  type="button"
                  onClick={() => onMarkRead(n.id)}
                  className="shrink-0 text-xs font-medium text-[#0F3A68] border border-slate-300 rounded px-2.5 py-1 hover:bg-slate-100"
                >
                  Mark Read
                </button>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
