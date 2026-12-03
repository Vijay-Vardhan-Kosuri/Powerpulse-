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

ROLE_DEFINITIONS = [
    (RoleCodes.SUPER_ADMIN, "Super Admin", "Platform owner with unrestricted global authority across all DISCOMs, RBAC, ML, and system settings."),
    (RoleCodes.DISCOM_ADMIN, "DISCOM Admin", "Distribution company administrator managing assigned organization consumers, divisions, staff, demand, and anomalies."),
    (RoleCodes.DATA_SCIENTIST, "Data Scientist / ML Analyst", "Data science specialist managing dataset ingestion, EDA, feature engineering, ML model training, evaluation, and predictions."),
    (RoleCodes.ELECTRICAL_ENGINEER, "Electrical Engineer / Grid Operations Officer", "Grid operations officer monitoring load demand, peak forecasts, high-risk areas, and operational anomaly alerts."),
    (RoleCodes.BILLING_OFFICER, "Billing Officer", "Utility billing specialist managing consumer bills, slab estimations, bill anomaly reviews, and billing reports."),
    (RoleCodes.FIELD_INSPECTOR, "Field Inspector", "Field officer inspecting assigned service areas, recording physical meter readings, and escalating suspicious anomalies."),
    (RoleCodes.ELECTRICITY_CONSUMER, "Electricity Consumer", "Individual household or consumer viewing personal consumption, bill estimates, benchmarks, and energy-saving advice."),
]


def get_client_ip(request) -> str | None:
    if request is None:
        return None
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_audit_event(
    request,
    action: str,
    resource_type: str,
    resource_id: str = "",
    details: dict | None = None,
    status: str = AuditLog.StatusChoices.SUCCESS,
    user=None,
):
    actor = user or (request.user if request and getattr(request, "user", None) and request.user.is_authenticated else None)
    AuditLog.objects.create(
        user=actor,
        username_snapshot=actor.username if actor else "anonymous",
        role_snapshot=actor.role_code if actor else "",
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id or ""),
        ip_address=get_client_ip(request),
        details=details or {},
        status=status,
    )


class HasPermissionCode(BasePermission):
    """DRF permission checking required_permission or permission_map on view."""

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or not user.is_active:
            return False

        # Check view-level action map first, then fallback to required_permission
        perm_code = None
        action = getattr(view, "action", None)
        perm_map = getattr(view, "permission_map", None)
        if perm_map and action and action in perm_map:
            perm_code = perm_map[action]
        elif hasattr(view, "required_permission"):
            perm_code = view.required_permission

        if perm_code is None:
            return True

        if isinstance(perm_code, (list, tuple)):
            allowed = any(user.has_perm_code(p) for p in perm_code)
        else:
            allowed = user.has_perm_code(perm_code)

        if not allowed:
            log_audit_event(
                request,
                action="ACCESS_DENIED",
                resource_type=view.__class__.__name__,
                details={"required_permission": perm_code},
                status=AuditLog.StatusChoices.DENIED,
            )
        return allowed


class IsSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
            and request.user.role_code == RoleCodes.SUPER_ADMIN
        )


def require_permissions(*perm_codes):
    """Factory returning a DRF BasePermission class requiring any of the provided permission codes."""
    class _RequiredPermission(BasePermission):
        def has_permission(self, request, view):
            user = request.user
            if not user or not user.is_authenticated or not user.is_active:
                return False
            allowed = any(user.has_perm_code(code) for code in perm_codes)
            if not allowed:
                log_audit_event(
                    request,
                    action="ACCESS_DENIED",
                    resource_type=view.__class__.__name__,
                    details={"required_permissions": list(perm_codes)},
                    status=AuditLog.StatusChoices.DENIED,
                )
            return allowed

    return _RequiredPermission


def is_global_role(user) -> bool:
    return user.role_code in (RoleCodes.SUPER_ADMIN, RoleCodes.DATA_SCIENTIST)


def scope_consumers_queryset(user, queryset):
    """Enforce strict organization, service area, and consumer-level data isolation."""
    role = user.role_code
    if role in (RoleCodes.SUPER_ADMIN, RoleCodes.DATA_SCIENTIST):
        return queryset
    if role == RoleCodes.ELECTRICITY_CONSUMER:
        return queryset.filter(user=user)
    if role == RoleCodes.FIELD_INSPECTOR:
        if user.assigned_service_area_id:
            return queryset.filter(service_area_id=user.assigned_service_area_id)
        if user.organization_id:
            return queryset.filter(organization_id=user.organization_id)
        return queryset.none()
    if user.organization_id:
        return queryset.filter(organization_id=user.organization_id)
    return queryset.none()


def get_role_permission_summary(role_code: str) -> dict:
    """Return permission count and module breakdown for a given RBAC role code."""
    codes = ROLE_DEFAULT_PERMISSIONS.get(role_code, [])
    modules = {}
    for code, _name, module, _desc in PERMISSION_CATALOG:
        if code in codes:
            modules.setdefault(module, []).append(code)
    return {"role_code": role_code, "total_permissions": len(codes), "modules": modules}
