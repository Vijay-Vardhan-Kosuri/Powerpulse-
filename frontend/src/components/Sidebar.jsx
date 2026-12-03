/** @component Sidebar — Responsive collapsible utility sidebar drawer. */
import React from "react";
import { X } from "lucide-react";
import NavigationMenu from "./NavigationMenu";

export default function Sidebar({ items, isOpen, onClose }) {
  return (
    <>
      {isOpen && (
        <div
          className="fixed inset-0 bg-slate-900/40 z-30 lg:hidden"
          onClick={onClose}
        />
      )}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-64 bg-white border-r border-slate-300 flex flex-col transition-transform duration-200 ${
          isOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        }`}
      >
        <div className="lg:hidden flex items-center justify-between px-4 py-3 border-b border-slate-200 bg-slate-50">
          <span className="text-xs font-bold uppercase tracking-wider text-[#0B2D52]">
            Portal Navigation
          </span>
          <button type="button" onClick={onClose} className="p-1 rounded hover:bg-slate-200">
            <X className="w-4 h-4 text-slate-600" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto">
          <NavigationMenu items={items} onNavigate={onClose} />
        </div>

        <div className="p-3 border-t border-slate-200 bg-slate-50 text-[11px] text-slate-500">
          <div className="font-semibold text-slate-700">PowerPulse v1.0</div>
          <div>RBAC &amp; ML Utility Platform</div>
        </div>
      </aside>
    </>
  );
}
