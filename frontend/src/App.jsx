import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";

import AnomaliesPage from "./pages/AnomaliesPage";
import AnalyticsPage from "./pages/AnalyticsPage";
import AuditLogsPage from "./pages/AuditLogsPage";
import BillPredictionPage from "./pages/BillPredictionPage";
import BillingPage from "./pages/BillingPage";
import ComparisonPage from "./pages/ComparisonPage";
import ConsumersPage from "./pages/ConsumersPage";
import DashboardPage from "./pages/DashboardPage";
import DatasetsPage from "./pages/DatasetsPage";
import { ClusteringPage, EdaPage } from "./pages/EdaClusteringPage";
import ForecastingPage from "./pages/ForecastingPage";
import InspectionsPage from "./pages/InspectionsPage";
import LoginPage from "./pages/LoginPage";
import MeterReadingsPage from "./pages/MeterReadingsPage";
import MLModelsPage from "./pages/MLModelsPage";
import MyConsumptionPage from "./pages/MyConsumptionPage";
import NotificationsPage from "./pages/NotificationsPage";
import OrganizationsPage from "./pages/OrganizationsPage";
import ProfilePage from "./pages/ProfilePage";
import RecommendationsPage from "./pages/RecommendationsPage";
import ReportsPage from "./pages/ReportsPage";
import RolesPage from "./pages/RolesPage";
import SystemSettingsPage from "./pages/SystemSettingsPage";
import UsersPage from "./pages/UsersPage";

function ProtectedRoute({ children, allowedRoles }) {
  const { user } = useAuth();
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (allowedRoles && !allowedRoles.includes(user.role_code)) {
    return <Navigate to="/dashboard" replace />;
  }
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
          <Route path="/users" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DISCOM_ADMIN"]}><UsersPage /></ProtectedRoute>} />
          <Route path="/roles" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN"]}><RolesPage /></ProtectedRoute>} />
          <Route path="/organizations" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DISCOM_ADMIN"]}><OrganizationsPage /></ProtectedRoute>} />
          <Route path="/consumers" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DISCOM_ADMIN", "BILLING_OFFICER", "FIELD_INSPECTOR"]}><ConsumersPage /></ProtectedRoute>} />
          <Route path="/datasets" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DATA_SCIENTIST"]}><DatasetsPage /></ProtectedRoute>} />
          <Route path="/analytics" element={<ProtectedRoute><AnalyticsPage /></ProtectedRoute>} />
          <Route path="/eda" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DATA_SCIENTIST"]}><EdaPage /></ProtectedRoute>} />
          <Route path="/clustering" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DATA_SCIENTIST"]}><ClusteringPage /></ProtectedRoute>} />
          <Route path="/bill-prediction" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DATA_SCIENTIST", "BILLING_OFFICER", "ELECTRICITY_CONSUMER"]}><BillPredictionPage /></ProtectedRoute>} />
          <Route path="/billing" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DISCOM_ADMIN", "BILLING_OFFICER"]}><BillingPage /></ProtectedRoute>} />
          <Route path="/anomalies" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DISCOM_ADMIN", "DATA_SCIENTIST", "ELECTRICAL_ENGINEER", "FIELD_INSPECTOR"]}><AnomaliesPage /></ProtectedRoute>} />
          <Route path="/forecasting" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DISCOM_ADMIN", "DATA_SCIENTIST", "ELECTRICAL_ENGINEER"]}><ForecastingPage /></ProtectedRoute>} />
          <Route path="/comparison" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DISCOM_ADMIN", "DATA_SCIENTIST", "ELECTRICAL_ENGINEER", "BILLING_OFFICER", "ELECTRICITY_CONSUMER"]}><ComparisonPage /></ProtectedRoute>} />
          <Route path="/ml-models" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DATA_SCIENTIST"]}><MLModelsPage /></ProtectedRoute>} />
          <Route path="/inspections" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DISCOM_ADMIN", "FIELD_INSPECTOR"]}><InspectionsPage /></ProtectedRoute>} />
          <Route path="/meter-readings" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DISCOM_ADMIN", "FIELD_INSPECTOR"]}><MeterReadingsPage /></ProtectedRoute>} />
          <Route path="/my-consumption" element={<ProtectedRoute allowedRoles={["ELECTRICITY_CONSUMER"]}><MyConsumptionPage /></ProtectedRoute>} />
          <Route path="/recommendations" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DISCOM_ADMIN", "ELECTRICITY_CONSUMER"]}><RecommendationsPage /></ProtectedRoute>} />
          <Route path="/reports" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN", "DISCOM_ADMIN", "DATA_SCIENTIST", "ELECTRICAL_ENGINEER", "BILLING_OFFICER"]}><ReportsPage /></ProtectedRoute>} />
          <Route path="/notifications" element={<ProtectedRoute><NotificationsPage /></ProtectedRoute>} />
          <Route path="/audit-logs" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN"]}><AuditLogsPage /></ProtectedRoute>} />
          <Route path="/settings" element={<ProtectedRoute allowedRoles={["SUPER_ADMIN"]}><SystemSettingsPage /></ProtectedRoute>} />
          <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
