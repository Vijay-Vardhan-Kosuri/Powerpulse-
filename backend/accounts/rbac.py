"""Centralized RBAC Permissions Matrix, DRF Permission Classes, and Audit Helpers."""
from functools import wraps
from rest_framework.permissions import BasePermission

from .models import AuditLog, RoleCodes


# Granular Permission Catalog
PERMISSION_CATALOG = [
    # User & RBAC
    ("users.view", "View Users", "RBAC & Users", "View user accounts within allowed scope"),
    ("users.manage", "Manage Users", "RBAC & Users", "Create, edit, deactivate users within allowed scope"),
    ("users.manage_admins", "Manage Administrative Roles", "RBAC & Users", "Create/manage admin accounts (Super Admin only)"),
    ("roles.view", "View Roles & Permissions", "RBAC & Users", "View application roles and permission matrix"),
    ("roles.manage", "Manage Roles & Permissions", "RBAC & Users", "Create/edit roles and assign permissions (Super Admin only)"),
    # Organizations & Service Areas
    ("organizations.view", "View Organizations", "Organizations", "View electricity distribution companies"),
    ("organizations.manage", "Manage Organizations", "Organizations", "Create/update electricity distribution companies"),
    ("service_areas.manage", "Manage Divisions & Service Areas", "Organizations", "Create/update operational divisions and service areas"),
    # Consumers & Meters
    ("consumers.view_all", "View Organization/All Consumers", "Consumers", "View consumer profiles and meters in scope"),
    ("consumers.manage", "Manage Consumers & Meters", "Consumers", "Create/edit consumer accounts and meters"),
    ("consumers.view_own", "View Own Consumer Profile", "Consumers", "View personal electricity consumer profile"),
    # Datasets & Consumption
    ("datasets.upload", "Upload & Validate Datasets", "Datasets", "Upload CSV/Excel electricity datasets and run preprocessing"),
    ("datasets.view", "View Dataset Upload History", "Datasets", "View uploaded datasets and processing logs"),
    ("datasets.export", "Export Processed Datasets", "Datasets", "Export cleaned electricity consumption datasets"),
    ("consumption.view_all", "View Organization/All Consumption", "Consumption", "View consumption records across allowed organization/area"),
    ("consumption.view_own", "View Own Consumption", "Consumption", "View personal electricity consumption history"),
    ("consumption.upload_own", "Upload Personal Meter/Usage Records", "Consumption", "Submit personal consumption records where permitted"),
    # Analytics & Comparison
    ("analytics.view", "View Consumption Analytics", "Analytics", "View daily/weekly/monthly/area/category analytics"),
    ("comparison.view_all", "Compare Households (Staff)", "Analytics", "Compare selected households, areas, and categories"),
    ("comparison.view_own", "Compare Own Usage vs Aggregated Benchmarks", "Analytics", "Compare personal usage with aggregated area/category stats"),
    # Billing & Prediction
    ("billing.view_all", "View Organization Bills", "Billing", "View billing history and analytics across scope"),
    ("billing.view_own", "View Own Bills", "Billing", "View personal utility bills and estimates"),
    ("billing.predict", "Predict Monthly Electricity Bill", "Billing", "Run ML monthly consumption & bill prediction"),
    ("billing.manage", "Generate & Manage Bills & Tariffs", "Billing", "Configure tariff slabs and generate billing records"),
    # ML & Data Science
    ("ml.eda", "Perform Exploratory Data Analysis", "Machine Learning", "Run EDA and feature engineering pipelines"),
    ("ml.train", "Train & Configure ML Models", "Machine Learning", "Train, evaluate, and activate ML models"),
    ("ml.evaluate", "View Model Metrics & Feature Importance", "Machine Learning", "Compare ML model metrics and evaluation results"),
    ("ml.clustering", "Run Household Clustering", "Machine Learning", "Run K-Means household consumption clustering"),
    # Forecasting & Anomalies
    ("forecast.view", "View Power Demand Forecasts", "Forecasting", "View short-term, monthly, and peak demand forecasts"),
    ("forecast.run", "Generate Power Demand Forecasts", "Forecasting", "Run demand forecasting pipelines"),
    ("anomalies.view", "View Anomaly Detection Alerts", "Anomalies", "View flagged abnormal consumption records"),
    ("anomalies.run", "Run Anomaly Detection Pipelines", "Anomalies", "Execute Isolation Forest / LOF / Statistical detection"),
    ("anomalies.investigate", "Investigate & Update Anomalies", "Anomalies", "Review and update anomaly investigation status"),
    # Field Inspections
    ("inspections.view", "View Inspection Reports", "Inspections", "View meter inspection assignments and reports"),
    ("inspections.submit", "Submit Meter Readings & Inspections", "Inspections", "Record meter readings, submit inspection reports, escalate cases"),
    # Recommendations, Reports, Notifications, Audit, Settings
    ("recommendations.view", "View Energy Recommendations", "Recommendations", "View/generate energy-saving recommendations"),
    ("reports.generate", "Generate & Export Reports", "Reports", "Export CSV, Excel, and PDF reports"),
    ("notifications.view", "View Notifications", "Notifications", "View and acknowledge notifications"),
    ("notifications.manage", "Broadcast Notifications", "Notifications", "Manage system alerts and notifications"),
    ("audit.view", "View Audit Logs", "Governance", "Access system audit trail"),
    ("settings.manage", "Manage System Settings", "Governance", "Configure global forecasting, anomaly, and app settings"),
]

ROLE_DEFAULT_PERMISSIONS = {
    RoleCodes.SUPER_ADMIN: [p[0] for p in PERMISSION_CATALOG],
    RoleCodes.DISCOM_ADMIN: [
        "users.view", "users.manage",
        "organizations.view", "service_areas.manage",
        "consumers.view_all", "consumers.manage",
        "datasets.view", "datasets.export",
        "consumption.view_all",
        "analytics.view", "comparison.view_all",
        "billing.view_all", "billing.predict", "billing.manage",
        "ml.evaluate",
        "forecast.view", "forecast.run",
        "anomalies.view", "anomalies.investigate",
        "inspections.view",
        "recommendations.view",
        "reports.generate",
        "notifications.view", "notifications.manage",
    ],
    RoleCodes.DATA_SCIENTIST: [
        "organizations.view",
        "consumers.view_all",
        "datasets.upload", "datasets.view", "datasets.export",
        "consumption.view_all",
        "analytics.view", "comparison.view_all",
        "billing.predict",
        "ml.eda", "ml.train", "ml.evaluate", "ml.clustering",
        "forecast.view", "forecast.run",
        "anomalies.view", "anomalies.run",
        "recommendations.view",
        "reports.generate",
        "notifications.view",
    ],
    RoleCodes.ELECTRICAL_ENGINEER: [
        "organizations.view",
        "consumers.view_all",
        "consumption.view_all",
        "analytics.view", "comparison.view_all",
        "forecast.view", "forecast.run",
        "anomalies.view",
        "inspections.view",
        "reports.generate",
        "notifications.view",
    ],
    RoleCodes.BILLING_OFFICER: [
        "organizations.view",
        "consumers.view_all",
        "consumption.view_all",
        "analytics.view", "comparison.view_all",
        "billing.view_all", "billing.predict", "billing.manage",
        "anomalies.view",
        "reports.generate",
        "notifications.view",
    ],
    RoleCodes.FIELD_INSPECTOR: [
        "consumers.view_all",
        "consumption.view_all",
        "anomalies.view", "anomalies.investigate",
        "inspections.view", "inspections.submit",
        "notifications.view",
    ],
    RoleCodes.ELECTRICITY_CONSUMER: [
        "consumers.view_own",
        "consumption.view_own", "consumption.upload_own",
        "comparison.view_own",
        "billing.view_own", "billing.predict",
        "recommendations.view",
        "notifications.view",
    ],
}
