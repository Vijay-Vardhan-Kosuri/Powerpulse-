/** @fileoverview JWT Session Provider & 7-Role RBAC Navigation Matrix for PowerPulse. */
import React, { createContext, useContext, useEffect, useState } from "react";
import apiClient from "../api/client";

const AuthContext = createContext(null);

/**
 * Exact Role-Based Navigation Matrix matching Section 9 of PowerPulse Specification.
 * Only menu items permitted for the logged-in role are displayed.
 */
export const ROLE_NAV_CONFIG = {
  SUPER_ADMIN: [
    { label: "Dashboard", path: "/dashboard", icon: "LayoutDashboard", group: "Overview" },
    { label: "User Management", path: "/users", icon: "Users", group: "Governance & RBAC" },
    { label: "Role & Permission Management", path: "/roles", icon: "ShieldCheck", group: "Governance & RBAC" },
    { label: "Organization Management", path: "/organizations", icon: "Building2", group: "Governance & RBAC" },
    { label: "Consumer Management", path: "/consumers", icon: "Home", group: "Utility Operations" },
    { label: "Dataset Management", path: "/datasets", icon: "Database", group: "Data & ML" },
    { label: "Consumption Analytics", path: "/analytics", icon: "BarChart3", group: "Analytics & AI" },
    { label: "Bill Prediction", path: "/bill-prediction", icon: "Calculator", group: "Analytics & AI" },
    { label: "Anomaly Detection", path: "/anomalies", icon: "AlertTriangle", group: "Analytics & AI" },
    { label: "Demand Forecasting", path: "/forecasting", icon: "TrendingUp", group: "Analytics & AI" },
    { label: "Household Comparison", path: "/comparison", icon: "GitCompare", group: "Analytics & AI" },
    { label: "ML Model Management", path: "/ml-models", icon: "Cpu", group: "Data & ML" },
    { label: "Reports", path: "/reports", icon: "FileSpreadsheet", group: "Reporting" },
    { label: "Notifications", path: "/notifications", icon: "Bell", group: "Reporting" },
    { label: "Audit Logs", path: "/audit-logs", icon: "ClipboardList", group: "Governance & RBAC" },
    { label: "System Settings", path: "/settings", icon: "Settings", group: "Governance & RBAC" },
  ],
  DISCOM_ADMIN: [
    { label: "Dashboard", path: "/dashboard", icon: "LayoutDashboard", group: "Overview" },
    { label: "Consumer Management", path: "/consumers", icon: "Home", group: "Operations" },
    { label: "Service Areas", path: "/organizations", icon: "MapPin", group: "Operations" },
    { label: "User & Staff Management", path: "/users", icon: "Users", group: "Operations" },
    { label: "Consumption Analytics", path: "/analytics", icon: "BarChart3", group: "Intelligence" },
    { label: "Bill Analytics", path: "/billing", icon: "Receipt", group: "Intelligence" },
    { label: "Anomaly Monitoring", path: "/anomalies", icon: "AlertTriangle", group: "Intelligence" },
    { label: "Demand Forecasting", path: "/forecasting", icon: "TrendingUp", group: "Intelligence" },
    { label: "Inspection Monitoring", path: "/inspections", icon: "Wrench", group: "Operations" },
    { label: "Reports", path: "/reports", icon: "FileSpreadsheet", group: "Reporting" },
    { label: "Notifications", path: "/notifications", icon: "Bell", group: "Reporting" },
  ],
  DATA_SCIENTIST: [
    { label: "Dashboard", path: "/dashboard", icon: "LayoutDashboard", group: "Overview" },
    { label: "Dataset Upload", path: "/datasets", icon: "UploadCloud", group: "Data Pipeline" },
    { label: "Data Preprocessing", path: "/datasets?tab=preprocessing", icon: "Filter", group: "Data Pipeline" },
    { label: "Exploratory Data Analysis", path: "/eda", icon: "Search", group: "Data Science" },
    { label: "Feature Engineering", path: "/eda?tab=features", icon: "Sliders", group: "Data Science" },
    { label: "Model Training", path: "/ml-models", icon: "Cpu", group: "Machine Learning" },
    { label: "Model Evaluation", path: "/ml-models?tab=evaluation", icon: "Award", group: "Machine Learning" },
    { label: "Bill Prediction", path: "/bill-prediction", icon: "Calculator", group: "Models" },
    { label: "Anomaly Detection", path: "/anomalies", icon: "AlertTriangle", group: "Models" },
    { label: "Demand Forecasting", path: "/forecasting", icon: "TrendingUp", group: "Models" },
    { label: "Household Clustering", path: "/clustering", icon: "Network", group: "Models" },
    { label: "Reports", path: "/reports", icon: "FileSpreadsheet", group: "Reporting" },
  ],
  ELECTRICAL_ENGINEER: [
    { label: "Dashboard", path: "/dashboard", icon: "LayoutDashboard", group: "Overview" },
    { label: "Power Demand Monitoring", path: "/analytics", icon: "Activity", group: "Grid Operations" },
    { label: "Peak Demand Forecast", path: "/forecasting", icon: "TrendingUp", group: "Grid Operations" },
    { label: "Area-wise Consumption", path: "/analytics?tab=areas", icon: "MapPin", group: "Grid Operations" },
    { label: "High-Risk Areas", path: "/anomalies?risk=HIGH", icon: "ShieldAlert", group: "Alerts" },
    { label: "Anomaly Alerts", path: "/anomalies", icon: "AlertTriangle", group: "Alerts" },
    { label: "Operational Reports", path: "/reports", icon: "FileSpreadsheet", group: "Reporting" },
  ],
  BILLING_OFFICER: [
    { label: "Dashboard", path: "/dashboard", icon: "LayoutDashboard", group: "Overview" },
    { label: "Consumer Records", path: "/consumers", icon: "Home", group: "Billing Operations" },
    { label: "Consumption Records", path: "/analytics", icon: "Zap", group: "Billing Operations" },
    { label: "Bill Estimation", path: "/bill-prediction", icon: "Calculator", group: "Billing Operations" },
    { label: "Billing History", path: "/billing", icon: "Receipt", group: "Billing Operations" },
    { label: "Billing Anomalies", path: "/billing?anomalies=true", icon: "AlertTriangle", group: "Audit" },
    { label: "Billing Reports", path: "/reports", icon: "FileSpreadsheet", group: "Reporting" },
  ],
  FIELD_INSPECTOR: [
    { label: "Dashboard", path: "/dashboard", icon: "LayoutDashboard", group: "Overview" },
    { label: "Assigned Consumers", path: "/consumers", icon: "Home", group: "Field Operations" },
    { label: "Meter Readings", path: "/meter-readings", icon: "Gauge", group: "Field Operations" },
    { label: "Anomaly Alerts", path: "/anomalies", icon: "AlertTriangle", group: "Field Operations" },
    { label: "Inspection Management", path: "/inspections", icon: "ClipboardCheck", group: "Inspections" },
    { label: "Inspection History", path: "/inspections?tab=history", icon: "History", group: "Inspections" },
  ],
  ELECTRICITY_CONSUMER: [
    { label: "Dashboard", path: "/dashboard", icon: "LayoutDashboard", group: "My Account" },
    { label: "My Electricity Usage", path: "/analytics", icon: "Zap", group: "Consumption" },
    { label: "My Bill Estimation", path: "/bill-prediction", icon: "Calculator", group: "Billing" },
    { label: "Consumption History", path: "/my-consumption", icon: "Calendar", group: "Consumption" },
    { label: "Usage Comparison", path: "/comparison", icon: "GitCompare", group: "Consumption" },
    { label: "Energy-Saving Recommendations", path: "/recommendations", icon: "Lightbulb", group: "Advisory" },
    { label: "Notifications", path: "/notifications", icon: "Bell", group: "Account" },
    { label: "My Profile", path: "/profile", icon: "UserCircle", group: "Account" },
  ],
};

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem("pp_user");
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [sessionExpiredMsg, setSessionExpiredMsg] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const handleExpired = () => {
      setUser(null);
      setSessionExpiredMsg("Your session has expired. Please sign in again.");
    };
    window.addEventListener("pp:session-expired", handleExpired);
    return () => window.removeEventListener("pp:session-expired", handleExpired);
  }, []);

  const refreshProfile = async () => {
    const token = localStorage.getItem("pp_access_token");
    if (!token) return null;
    try {
      const res = await apiClient.get("/auth/profile/");
      setUser(res.data);
      localStorage.setItem("pp_user", JSON.stringify(res.data));
      return res.data;
    } catch {
      return null;
    }
  };

  const login = async (username, password) => {
    setLoading(true);
    setSessionExpiredMsg("");
    try {
      const res = await apiClient.post("/auth/login/", { username, password });
      localStorage.setItem("pp_access_token", res.data.access);
      localStorage.setItem("pp_refresh_token", res.data.refresh);
      localStorage.setItem("pp_user", JSON.stringify(res.data.user));
      setUser(res.data.user);
      return res.data.user;
    } finally {
      setLoading(false);
    }
  };

  const registerConsumer = async (payload) => {
    setLoading(true);
    try {
      const res = await apiClient.post("/auth/register/", payload);
      localStorage.setItem("pp_access_token", res.data.access);
      localStorage.setItem("pp_refresh_token", res.data.refresh);
      localStorage.setItem("pp_user", JSON.stringify(res.data.user));
      setUser(res.data.user);
      return res.data;
    } finally {
      setLoading(false);
    }
  };

  const logout = async () => {
    const refresh = localStorage.getItem("pp_refresh_token");
    try {
      await apiClient.post("/auth/logout/", { refresh });
    } catch {
      // Ignore logout network failures
    } finally {
      localStorage.removeItem("pp_access_token");
      localStorage.removeItem("pp_refresh_token");
      localStorage.removeItem("pp_user");
      setUser(null);
    }
  };

  const hasPermission = (permCode) => {
    if (!user) return false;
    if (user.role_code === "SUPER_ADMIN") return true;
    return (user.permissions || []).includes(permCode);
  };

  const navItems = user ? ROLE_NAV_CONFIG[user.role_code] || [] : [];

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        sessionExpiredMsg,
        setSessionExpiredMsg,
        login,
        logout,
        registerConsumer,
        refreshProfile,
        hasPermission,
        navItems,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
