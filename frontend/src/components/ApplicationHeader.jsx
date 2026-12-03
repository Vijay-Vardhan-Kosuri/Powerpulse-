/** @component ApplicationHeader — Institutional navy utility masthead with DISCOM badge, notification bell, and logout. */
import React from "react";
import { Bell, LogOut, Menu, Shield, UserCircle, Zap } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function ApplicationHeader({ onToggleSidebar, unreadCount = 0 }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <header className="bg-[#0B2D52] text-white border-b-4 border-[#0284C7] shadow-sm sticky top-0 z-30">
      <div className="px-4 lg:px-6 py-2.5 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onToggleSidebar}
            className="lg:hidden p-1.5 rounded border border-slate-500 hover:bg-[#134074]"
            aria-label="Toggle Navigation"
          >
            <Menu className="w-5 h-5" />
          </button>

          {/* Utility Portal CSS + Lucide Emblem (No AI images) */}
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded border-2 border-sky-300 bg-[#0F3A68] flex items-center justify-center shadow-inner">
              <Zap className="w-5 h-5 text-amber-300" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-lg font-bold tracking-tight text-white">PowerPulse</span>
                <span className="hidden sm:inline-block text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded bg-sky-800/80 border border-sky-500/40 text-sky-100">
                  Utility Intelligence Portal
                </span>
              </div>
              <p className="text-[11px] text-slate-300 leading-tight hidden sm:block">
                Electricity Consumption Analytics, Bill Estimation &amp; Power Demand Forecasting
              </p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {user?.organization_name && (
            <div className="hidden md:flex flex-col items-end text-right border-r border-slate-600 pr-3">
              <span className="text-[10px] uppercase tracking-wider text-sky-200">Assigned DISCOM</span>
              <span className="text-xs font-semibold text-white">{user.organization_code || user.organization_name}</span>
            </div>
          )}

          <button
            type="button"
            onClick={() => navigate("/notifications")}
            className="relative p-2 rounded border border-slate-600 hover:bg-[#134074] transition-colors"
            title="Notifications"
          >
            <Bell className="w-4 h-4 text-slate-100" />
            {unreadCount > 0 && (
              <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-amber-500 text-[#0B2D52] text-[10px] font-bold flex items-center justify-center">
                {unreadCount > 99 ? "99+" : unreadCount}
              </span>
            )}
          </button>

          <div
            onClick={() => navigate("/profile")}
            className="hidden sm:flex items-center gap-2 px-2.5 py-1 rounded bg-[#103865] border border-slate-600 cursor-pointer hover:bg-[#15457A]"
          >
            <UserCircle className="w-4 h-4 text-sky-300" />
            <div className="text-left">
              <div className="text-xs font-semibold leading-tight">{user?.username}</div>
              <div className="text-[10px] text-sky-200 flex items-center gap-1">
                <Shield className="w-2.5 h-2.5" />
                {user?.role_name}
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={handleLogout}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-slate-800/90 hover:bg-red-700 border border-slate-500 text-xs font-semibold text-white transition-colors"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Logout</span>
          </button>
        </div>
      </div>
    </header>
  );
}
