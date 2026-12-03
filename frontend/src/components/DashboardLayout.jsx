/** @component DashboardLayout — Unified page shell combining ApplicationHeader, Sidebar, title strip, and footer. */
import React, { useEffect, useState } from "react";
import apiClient from "../api/client";
import { useAuth } from "../context/AuthContext";
import ApplicationHeader from "./ApplicationHeader";
import Sidebar from "./Sidebar";

export default function DashboardLayout({ title, subtitle, actions, children }) {
  const { navItems, user } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    let active = true;
    const fetchUnread = async () => {
      try {
        const res = await apiClient.get("/notifications/?is_read=false");
        if (active) {
          const count = res.data?.count ?? (Array.isArray(res.data) ? res.data.length : 0);
          setUnreadCount(count);
        }
      } catch {
        // Ignore transient fetch errors
      }
    };
    if (user) fetchUnread();
    return () => {
      active = false;
    };
  }, [user]);

  return (
    <div className="min-h-screen flex flex-col bg-slate-100">
      <ApplicationHeader
        onToggleSidebar={() => setSidebarOpen((v) => !v)}
        unreadCount={unreadCount}
      />

      <div className="flex-1 flex min-h-0">
        <Sidebar
          items={navItems}
          isOpen={sidebarOpen}
          onClose={() => setSidebarOpen(false)}
        />

        <main className="flex-1 min-w-0 flex flex-col">
          {/* Formal Utility Page Header Strip */}
          <div className="bg-white border-b border-slate-300 px-4 lg:px-6 py-3.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div>
              <h1 className="text-lg font-bold text-[#0B2D52] tracking-tight">{title}</h1>
              {subtitle && <p className="text-xs text-slate-600 mt-0.5">{subtitle}</p>}
            </div>
            {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
          </div>

          <div className="p-4 lg:p-6 flex-1 space-y-5">{children}</div>

          <footer className="bg-white border-t border-slate-300 px-6 py-2.5 text-[11px] text-slate-500 flex flex-col sm:flex-row items-center justify-between gap-2">
            <span>PowerPulse Electricity Consumption &amp; Power Demand Intelligence System</span>
            <span>Role-Isolated Secure Utility Portal | Academic &amp; Enterprise Analytical Platform</span>
          </footer>
        </main>
      </div>
    </div>
  );
}
