/** @component NavigationMenu — Role-grouped sidebar navigation menu driven by RBAC ROLE_NAV_CONFIG. */
import React from "react";
import * as LucideIcons from "lucide-react";
import { NavLink, useLocation } from "react-router-dom";

export default function NavigationMenu({ items = [], onNavigate }) {
  const location = useLocation();
  const currentFull = `${location.pathname}${location.search}`;

  const grouped = items.reduce((acc, item) => {
    const grp = item.group || "Navigation";
    if (!acc[grp]) acc[grp] = [];
    acc[grp].push(item);
    return acc;
  }, {});

  return (
    <nav className="space-y-4 py-3">
      {Object.entries(grouped).map(([groupName, groupItems]) => (
        <div key={groupName}>
          <div className="px-4 pb-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-400">
            {groupName}
          </div>
          <ul className="space-y-0.5">
            {groupItems.map((item) => {
              const IconComponent = LucideIcons[item.icon] || LucideIcons.ChevronRight;
              const isExact = item.path.includes("?")
                ? currentFull === item.path
                : location.pathname === item.path && !location.search;
              return (
                <li key={item.path + item.label}>
                  <NavLink
                    to={item.path}
                    onClick={onNavigate}
                    className={`flex items-center gap-2.5 px-4 py-2 text-xs font-medium border-l-4 transition-colors ${
                      isExact
                        ? "bg-blue-50 text-[#0B2D52] border-[#0284C7] font-semibold"
                        : "text-slate-700 border-transparent hover:bg-slate-100 hover:text-[#0B2D52]"
                    }`}
                  >
                    <IconComponent className={`w-4 h-4 shrink-0 ${isExact ? "text-[#0284C7]" : "text-slate-500"}`} />
                    <span className="truncate">{item.label}</span>
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}
