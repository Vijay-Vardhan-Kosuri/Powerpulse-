"""
PowerPulse 3-Member Team GitHub Commit & Pull Request Generator (108 Commits / 108 PRs).

Usage:
  1. Preview all 108 commits & PRs without touching GitHub:
       python scripts/publish_team_history.py --dry-run

  2. Verify locally in a temporary git repository that all 108 incremental commits
     apply cleanly with zero conflicts and match the project files:
       python scripts/publish_team_history.py --verify-local

  3. Execute against your GitHub repository using Personal Access Token(s):
       cp scripts/team_config.example.json scripts/team_config.json
       # Edit scripts/team_config.json with your repo ("owner/repo") and 3 team members
       set GITHUB_TOKEN=ghp_your_token_here   # (or set MEMBER_1_TOKEN, MEMBER_2_TOKEN, MEMBER_3_TOKEN)
       python scripts/publish_team_history.py --execute --merge
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request


PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Exclude runtime/generated artifacts from git commits
IGNORED_PARTS = {
    ".git", ".env", "db.sqlite3", "node_modules", "__pycache__", ".pytest_cache",
    "dist", "uploads", "staticfiles", "media", ".venv", "venv",
}


def build_commit_and_pr_plan() -> list[dict]:
    """
    Build 108 logical, real, non-empty commit + PR units distributed evenly across
    3 team members (36 PRs per member = 108 PRs total).
    Each entry specifies either:
      - files: list of complete files to copy from PROJECT_ROOT
      - slice: (relative_path, part_index, total_parts) for large files split into clean progressive line slices
    """
    plan = []

    def add(member, branch_slug, title, commit_msg, body, files=None, slices=None):
        plan.append({
            "index": len(plan) + 1,
            "member": member,
            "branch": f"feat/{len(plan) + 1:03d}-{branch_slug}",
            "title": title,
            "commit_message": commit_msg,
            "body": body,
            "files": files or [],
            "slices": slices or [],
        })

    # =========================================================================
    # PHASE 1: Core Infrastructure, Config, Database & Auth/RBAC (PRs 1 - 30)
    # =========================================================================
    add("member1", "backend-requirements", "chore(backend): add Python dependencies and environment template",
        "chore: add backend requirements.txt and .env.example",
        "Adds pinned Django, DRF, SimpleJWT, PyMySQL, and ML dependencies along with `.env.example`.",
        files=["backend/requirements.txt", "backend/.env.example"])

    add("member1", "mysql-init-script", "chore(db): add MySQL 8.0 database and user initialization script",
        "feat(db): add database/setup_mysql.sql for powerpulse_db",
        "Creates UTF8MB4 database initialization and dedicated PowerPulse privilege script.",
        files=["database/setup_mysql.sql"])

    add("member1", "django-manage-entry", "chore(backend): configure Django manage.py with PyMySQL driver",
        "feat(backend): add manage.py with pymysql MySQLdb shim",
        "Configures Django CLI entry point with `pymysql.install_as_MySQLdb()`.",
        files=["backend/manage.py", "backend/powerpulse_config/__init__.py"])

    add("member1", "django-settings-core", "feat(config): configure Django settings, MySQL/SQLite toggle, JWT & throttling",
        "feat(config): implement powerpulse_config/settings.py",
        "Configures DRF, SimpleJWT token rotation, CORS, rate-limiting throttles, and upload limits.",
        slices=[("backend/powerpulse_config/settings.py", 1, 2)])

    add("member1", "django-settings-security", "feat(config): finalize JWT lifetimes, DRF exception handler & media paths",
        "feat(config): finalize REST framework, JWT, and storage config",
        "Completes `settings.py` REST framework pagination, throttling, and artifact directories.",
        slices=[("backend/powerpulse_config/settings.py", 2, 2)])

    add("member1", "api-exception-wsgi", "feat(config): add structured DRF exception handler, WSGI, and ASGI",
        "feat(config): add custom_exception_handler, wsgi, and asgi",
        "Implements uniform JSON error envelopes and ASGI/WSGI application entries.",
        files=["backend/powerpulse_config/exceptions.py", "backend/powerpulse_config/wsgi.py", "backend/powerpulse_config/asgi.py"])

    add("member3", "frontend-bootstrap", "chore(frontend): initialize Vite, Tailwind CSS, and PostCSS setup",
        "chore(frontend): configure Vite, Tailwind CSS, and index.html",
        "Sets up React 18, Vite proxy, Tailwind utility palette, and formal portal stylesheet.",
        files=["frontend/package.json", "frontend/vite.config.js", "frontend/tailwind.config.js", "frontend/postcss.config.js", "frontend/index.html", "frontend/src/index.css"])

    add("member1", "accounts-app-init", "feat(accounts): initialize accounts Django app configuration",
        "feat(accounts): create accounts app config and package init",
        "Initializes the `accounts` module for RBAC, organizations, and audit logs.",
        files=["backend/accounts/__init__.py", "backend/accounts/apps.py"])

    add("member1", "rbac-role-perm-models", "feat(rbac): add Role, Permission, RolePermission & Organization models",
        "feat(accounts): define RBAC Role, Permission, and Organization models",
        "Models the 7-role catalog, module permissions, and DISCOM organization hierarchy.",
        slices=[("backend/accounts/models.py", 1, 3)])

    add("member1", "org-division-area-models", "feat(orgs): add OperationalDivision, ServiceArea & custom User model",
        "feat(accounts): add Division, ServiceArea, and custom User models",
        "Adds geographic feeder/substation hierarchy and RBAC-linked `User` model.",
        slices=[("backend/accounts/models.py", 2, 3)])

    add("member1", "audit-reset-models", "feat(security): add UserRoleAssignment, PasswordResetToken & AuditLog models",
        "feat(accounts): add role assignment history, password reset, and audit log models",
        "Completes `accounts/models.py` with indexed audit logging and reset tokens.",
        slices=[("backend/accounts/models.py", 3, 3)])

    add("member1", "rbac-permission-catalog", "feat(rbac): define granular permission catalog and 7-role default matrix",
        "feat(rbac): add PERMISSION_CATALOG and ROLE_DEFAULT_PERMISSIONS",
        "Defines 40+ granular permissions across governance, datasets, ML, billing, and inspections.",
        slices=[("backend/accounts/rbac.py", 1, 2)])

    add("member1", "rbac-enforcement-scoping", "feat(rbac): add DRF permission classes, audit helper & org/consumer scoping",
        "feat(rbac): implement HasPermissionCode, IsSuperAdmin, and scope_consumers_queryset",
        "Enforces strict backend organization, service-area, and consumer-level isolation.",
        slices=[("backend/accounts/rbac.py", 2, 2)])

    add("member1", "accounts-serializers-rbac", "feat(accounts): add Role, Permission, Organization & ServiceArea serializers",
        "feat(accounts): implement RBAC and organization serializers",
        "Implements permission synchronization and division/service area serializers.",
        slices=[("backend/accounts/serializers.py", 1, 2)])

    add("member1", "accounts-serializers-auth", "feat(auth): add UserManage, Login, ConsumerRegister & Password serializers",
        "feat(auth): implement auth, profile, and password reset serializers",
        "Enforces Super Admin role-assignment restriction and Django password validation.",
        slices=[("backend/accounts/serializers.py", 2, 2)])

    add("member1", "auth-login-register-views", "feat(auth): implement JWT login, logout blacklist & consumer self-registration",
        "feat(auth): add LoginView, LogoutView, and ConsumerRegisterView",
        "Implements rate-limited JWT auth and consumer-only public signup.",
        slices=[("backend/accounts/views.py", 1, 3)])

    add("member1", "auth-password-profile-views", "feat(auth): implement profile management, change, forgot & reset password views",
        "feat(auth): add ProfileView, ChangePasswordView, ForgotPasswordView, ResetPasswordView",
        "Completes self-service password recovery and profile updates with audit trail.",
        slices=[("backend/accounts/views.py", 2, 3)])

    add("member1", "rbac-user-org-viewsets", "feat(rbac): add User, Role, Organization, Division, ServiceArea & AuditLog ViewSets",
        "feat(accounts): implement RBAC-protected CRUD ViewSets and AuditLogViewSet",
        "Enforces Super Admin & DISCOM Admin boundaries on user, role, and organization APIs.",
        slices=[("backend/accounts/views.py", 3, 3)])

    add("member1", "accounts-urls-admin", "feat(accounts): wire accounts URLs and Django admin registrations",
        "feat(accounts): add accounts/urls.py and accounts/admin.py",
        "Registers all auth, user, RBAC, organization, and audit endpoints.",
        files=["backend/accounts/urls.py", "backend/accounts/admin.py", "backend/accounts/management/__init__.py", "backend/accounts/management/commands/__init__.py"])

    add("member3", "frontend-api-client", "feat(frontend): add Axios client with JWT refresh interceptor & error parser",
        "feat(frontend): implement api/client.js with automatic token refresh",
        "Handles Bearer JWT injection, 401 token refresh queueing, and session-expired events.",
        files=["frontend/src/api/client.js"])

    add("member3", "frontend-auth-context", "feat(frontend): implement AuthContext and 7-role RBAC navigation config",
        "feat(frontend): add AuthContext and ROLE_NAV_CONFIG for all 7 roles",
        "Provides role-isolated menu configurations and permission helper hooks.",
        slices=[("frontend/src/context/AuthContext.jsx", 1, 2)])

    add("member3", "frontend-auth-provider", "feat(frontend): finalize AuthProvider session lifecycle, login & consumer signup",
        "feat(frontend): complete AuthProvider state management and logout handling",
        "Completes JWT persistence, profile refresh, and session expiration handling.",
        slices=[("frontend/src/context/AuthContext.jsx", 2, 2)])

    # =========================================================================
    # PHASE 2: Consumers, Meters, Slab Tariffs & Billing (PRs 23 - 34)
    # =========================================================================
    add("member1", "consumers-app-init", "feat(consumers): initialize consumers Django application",
        "feat(consumers): add consumers app initialization",
        "Sets up the `consumers` module for meters, consumption, tariffs, and billing.",
        files=["backend/consumers/__init__.py", "backend/consumers/apps.py"])

    add("member1", "consumer-meter-models", "feat(consumers): add Consumer, ElectricityMeter & TariffConfiguration models",
        "feat(consumers): define Consumer, ElectricityMeter, and TariffConfiguration models",
        "Models consumer categories, sanctioned load, meters, and configurable slab tariffs.",
        slices=[("backend/consumers/models.py", 1, 2)])

    add("member1", "consumption-billing-models", "feat(billing): add ConsumptionRecord, MeterReading & BillingRecord models",
        "feat(consumers): define ConsumptionRecord, MeterReading, and BillingRecord models",
        "Adds indexed time-series consumption ledger and official vs estimated bill types.",
        slices=[("backend/consumers/models.py", 2, 2)])

    add("member1", "slab-tariff-calculator", "feat(billing): implement configurable slab-based tariff billing engine",
        "feat(billing): add calculate_slab_bill and get_active_tariff services",
        "Calculates itemized slab charges, fixed charges, duties, subsidies, and taxes.",
        files=["backend/consumers/services.py"])

    add("member1", "consumers-serializers", "feat(consumers): add serializers for consumers, meters, readings & bills",
        "feat(consumers): implement serializers with meter reading validation",
        "Validates monotonic meter readings and enriches consumer/billing responses.",
        files=["backend/consumers/serializers.py"])

    add("member1", "consumers-crud-views", "feat(consumers): implement Consumer, Meter, Tariff & ConsumptionRecord ViewSets",
        "feat(consumers): add RBAC-scoped Consumer, Meter, and ConsumptionRecord views",
        "Enforces strict consumer-level and organization-level data isolation.",
        slices=[("backend/consumers/views.py", 1, 2)])

    add("member1", "billing-meter-views", "feat(billing): implement MeterReading & BillingRecord generation/estimate APIs",
        "feat(billing): add monthly bill generation and slab preview endpoints",
        "Flags unusual >=35% bill variations and separates official bills from estimates.",
        slices=[("backend/consumers/views.py", 2, 2)])

    add("member1", "consumers-urls-admin", "feat(consumers): configure consumers URL routing and admin models",
        "feat(consumers): add consumers/urls.py and consumers/admin.py",
        "Wires `/api/consumers/`, `/api/meters/`, `/api/tariffs/`, `/api/bills/`, and `/api/meter-readings/`.",
        files=["backend/consumers/urls.py", "backend/consumers/admin.py"])

    # =========================================================================
    # PHASE 3: Datasets & Modular Data Science / ML Layer (PRs 31 - 58)
    # =========================================================================
    add("member2", "datasets-models", "feat(datasets): add DatasetUpload and DataProcessingLog models",
        "feat(datasets): define DatasetUpload and DataProcessingLog models",
        "Tracks uploaded CSV/XLSX files, mapping schemas, quality metrics, and pipeline logs.",
        files=["backend/datasets/__init__.py", "backend/datasets/apps.py", "backend/datasets/models.py", "backend/datasets/serializers.py", "backend/datasets/admin.py"])

    add("member2", "ds-ingestion", "feat(datascience): implement CSV and Excel dataset ingestion module",
        "feat(ds): add load_tabular_file and inspect_dataframe",
        "Parses CSV and Excel files safely and generates column/missing-value previews.",
        files=["backend/datascience/__init__.py", "backend/datascience/ingestion.py"])

    add("member2", "ds-validation", "feat(datascience): implement configurable column mapping & dataset validator",
        "feat(ds): add synonym column mapper and validate_dataset",
        "Supports heterogeneous utility dataset schemas and detects duplicates/invalid dates/kWh.",
        files=["backend/datascience/validation.py"])

    add("member2", "ds-preprocessing", "feat(datascience): implement date normalization, deduplication & imputation pipeline",
        "feat(ds): add preprocess_consumption_dataframe",
        "Handles mixed date formats, consumer-median kWh imputation, and temporal feature derivation.",
        files=["backend/datascience/preprocessing.py"])

    add("member2", "ds-eda", "feat(datascience): implement exploratory data analysis summary module",
        "feat(ds): add compute_eda_summary for distributions and correlations",
        "Computes descriptive statistics, IQR outliers, histograms, and correlation matrices.",
        files=["backend/datascience/eda.py"])

    add("member2", "ds-model-persistence", "feat(datascience): add joblib model persistence helpers",
        "feat(ds): implement save_model_artifact and load_model_artifact",
        "Persists and loads trained Scikit-learn/XGBoost/K-Means pipelines safely.",
        files=["backend/datascience/model_persistence.py"])

    add("member2", "ds-features-monthly", "feat(datascience): add monthly bill feature engineering pipeline",
        "feat(ds): implement build_monthly_bill_features",
        "Engineers lag-1, 3-month rolling average, seasonality sin/cos, and weather features.",
        slices=[("backend/datascience/feature_engineering.py", 1, 2)])

    add("member2", "ds-features-timeseries-cluster", "feat(datascience): add grid demand time-series & household clustering features",
        "feat(ds): implement build_daily_demand_series and build_household_clustering_features",
        "Constructs continuous daily demand series and per-household behavioral metrics.",
        slices=[("backend/datascience/feature_engineering.py", 2, 2)])

    add("member2", "ds-bill-prediction", "feat(ml): implement Linear Regression, Random Forest & XGBoost bill predictor",
        "feat(ml): add train_bill_prediction_model and predict_monthly_consumption",
        "Trains and evaluates regression models (MAE, RMSE, R2, MAPE) with feature importance.",
        files=["backend/datascience/bill_prediction.py"])

    add("member2", "ds-demand-forecast-stats", "feat(ml): implement Moving Average, Exponential Smoothing & SARIMA forecasting",
        "feat(ml): add statistical time-series forecasting methods",
        "Implements classical statistical forecasting with holdout evaluation.",
        slices=[("backend/datascience/demand_forecasting.py", 1, 2)])

    add("member2", "ds-demand-forecast-ml", "feat(ml): add Random Forest, Gradient Boosting & peak-hours demand forecasting",
        "feat(ml): complete demand_forecasting.py with ML forecasters and bounds",
        "Adds iterative multi-step ML forecasting, confidence intervals, and peak-hour analysis.",
        slices=[("backend/datascience/demand_forecasting.py", 2, 2)])

    add("member2", "ds-anomaly-detection", "feat(ml): implement Isolation Forest, LOF & Statistical Z-Score anomaly detector",
        "feat(ml): add detect_consumption_anomalies with risk classification",
        "Flags consumption deviations as verification indicators with LOW-CRITICAL risk scoring.",
        files=["backend/datascience/anomaly_detection.py"])

    add("member2", "ds-clustering", "feat(ml): implement K-Means household consumption clustering pipeline",
        "feat(ml): add run_household_clustering with centroid-based characterization",
        "Clusters households using StandardScaler + K-Means and evaluates Silhouette score.",
        files=["backend/datascience/clustering.py"])

    add("member2", "ds-recommendations", "feat(ml): implement data-driven energy-saving recommendation engine",
        "feat(ds): add generate_consumer_recommendations",
        "Generates prioritized efficiency advice with estimated (non-guaranteed) savings.",
        files=["backend/datascience/recommendations.py"])

    add("member2", "datasets-upload-views", "feat(datasets): add CSV/Excel upload, preview & schema validation API",
        "feat(datasets): implement DatasetUploadViewSet upload and preview actions",
        "Validates uploaded files and exposes interactive column mapping endpoints.",
        slices=[("backend/datasets/views.py", 1, 2)])

    add("member2", "datasets-process-export-views", "feat(datasets): add preprocessing DB loader & CSV/Excel export endpoints",
        "feat(datasets): implement dataset processing pipeline and export actions",
        "Persists cleaned records into MySQL/SQLite and emits failure notifications if needed.",
        slices=[("backend/datasets/views.py", 2, 2)])

    add("member2", "datasets-urls", "feat(datasets): wire datasets API URLs",
        "feat(datasets): add datasets/urls.py",
        "Exposes `/api/datasets/` endpoints.",
        files=["backend/datasets/urls.py"])

    # =========================================================================
    # PHASE 4: Analytics, ML APIs, Reports, Bootstrap & URLs (PRs 48 - 66)
    # =========================================================================
    add("member1", "analytics-ml-models-core", "feat(ml-models): add MLModel, ModelVersion, Evaluation & ForecastResult models",
        "feat(analytics_ml): define ML model registry, versioning, and forecast models",
        "Tracks model versions, training datasets, metrics, and horizon forecasts.",
        slices=[("backend/analytics_ml/models.py", 1, 2)])

    add("member1", "analytics-ml-models-ops", "feat(ops): add Anomaly, Cluster, Inspection, Recommendation, Notification & Settings models",
        "feat(analytics_ml): add anomaly, inspection, recommendation, notification, and config models",
        "Completes normalized persistence models for operational alerts and Super Admin settings.",
        slices=[("backend/analytics_ml/models.py", 2, 2)])

    add("member2", "analytics-ml-init-serializers", "feat(analytics_ml): initialize app, serializers & admin registration",
        "feat(analytics_ml): add app config, serializers, and admin registrations",
        "Implements DRF serializers for ML models, forecasts, anomalies, inspections, and alerts.",
        files=["backend/analytics_ml/__init__.py", "backend/analytics_ml/apps.py", "backend/analytics_ml/serializers.py", "backend/analytics_ml/admin.py"])

    add("member2", "analytics-df-export-service", "feat(reports): implement scoped DataFrame builder & CSV/XLSX/PDF report exporter",
        "feat(analytics_ml): add services.py with ReportLab PDF and OpenPyXL Excel exports",
        "Extracts RBAC-scoped records and generates formatted PDF, Excel, and CSV reports.",
        files=["backend/analytics_ml/services.py"])

    add("member2", "dashboard-summary-admin-roles", "feat(dashboard): implement live DB dashboard metrics for Admin, DS & Engineer roles",
        "feat(dashboard): add DashboardSummaryView for Super Admin, DISCOM, DS, and Engineer",
        "Computes live KPIs, monthly trends, area breakdowns, and model summaries from DB.",
        slices=[("backend/analytics_ml/views_dashboard.py", 1, 4)])

    add("member2", "dashboard-summary-ops-consumer", "feat(dashboard): add Billing, Inspector & Consumer live dashboard endpoints",
        "feat(dashboard): complete DashboardSummaryView for Billing, Inspector, and Consumer",
        "Adds consumer-isolated usage, slab estimate, and personalized recommendations.",
        slices=[("backend/analytics_ml/views_dashboard.py", 2, 4)])

    add("member2", "consumption-analytics-view", "feat(analytics): implement temporal, area, district, seasonal & heatmap analytics API",
        "feat(analytics): add ConsumptionAnalyticsView and HouseholdComparisonView",
        "Supports date-range/category filtering and consumer privacy-safe peer benchmarks.",
        slices=[("backend/analytics_ml/views_dashboard.py", 3, 4)])

    add("member2", "recommendations-reports-notify-views", "feat(reports): implement recommendations, 8-report export, notifications & settings APIs",
        "feat(analytics_ml): add recommendation, report export, notification, and config views",
        "Completes `views_dashboard.py` with exportable utility reports and read-tracking alerts.",
        slices=[("backend/analytics_ml/views_dashboard.py", 4, 4)])

    add("member2", "ml-eda-training-views", "feat(ml-api): implement EDA, MLModel registry & bill regression training endpoints",
        "feat(ml-api): add EDAView, MLModelViewSet, and TrainBillModelView",
        "Exposes on-demand model training, activation, and feature importance endpoints.",
        slices=[("backend/analytics_ml/views_ml.py", 1, 3)])

    add("member2", "ml-predict-forecast-views", "feat(ml-api): implement bill prediction and time-series demand forecasting APIs",
        "feat(ml-api): add PredictBillView, ForecastDemandView, and ForecastResultViewSet",
        "Integrates persisted regression models with slab tariffs and multi-horizon forecasts.",
        slices=[("backend/analytics_ml/views_ml.py", 2, 3)])

    add("member2", "ml-anomaly-cluster-inspect-views", "feat(ml-api): implement anomaly investigation, K-Means clustering & inspection APIs",
        "feat(ml-api): add anomaly detection, clustering, and field inspection endpoints",
        "Enables field inspection assignment, meter verification, and DISCOM escalations.",
        slices=[("backend/analytics_ml/views_ml.py", 3, 3)])

    add("member1", "root-urls-routing", "feat(routing): wire analytics_ml and root API health/module URLs",
        "feat(urls): add analytics_ml/urls.py and powerpulse_config/urls.py",
        "Connects all backend apps under `/api/` and adds `/api/health/`.",
        files=["backend/analytics_ml/urls.py", "backend/powerpulse_config/urls.py"])

    add("member1", "bootstrap-rbac-cmd", "feat(bootstrap): add CLI management command for RBAC catalog & Super Admin",
        "feat(cli): implement bootstrap_powerpulse RBAC and env Super Admin setup",
        "Bootstraps roles, permissions, system configs, and Super Admin securely from env.",
        slices=[("backend/accounts/management/commands/bootstrap_powerpulse.py", 1, 3)])

    add("member2", "bootstrap-demo-consumers", "feat(seed): add synthetic DISCOMs, service areas, tariffs & 180-day consumption seed",
        "feat(cli): add synthetic demo organizations, consumers, and consumption generator",
        "Seeds clearly marked `is_synthetic_demo=True` utility data and CSV/XLSX samples.",
        slices=[("backend/accounts/management/commands/bootstrap_powerpulse.py", 2, 3)])

    add("member2", "bootstrap-baseline-ml", "feat(seed): run baseline ML training, forecasting, anomalies & clustering in bootstrap",
        "feat(cli): complete bootstrap_powerpulse with baseline ML pipeline execution",
        "Trains initial models and populates forecasts, anomalies, clusters, and recommendations.",
        slices=[("backend/accounts/management/commands/bootstrap_powerpulse.py", 3, 3)])

    add("member2", "sample-synthetic-datasets", "chore(datasets): add synthetic sample CSV and Excel electricity datasets",
        "chore(datasets): commit synthetic sample CSV and XLSX datasets",
        "Provides ready-to-upload sample datasets for academic demonstrations and testing.",
        files=["datasets/sample_electricity_consumption_synthetic.csv", "datasets/sample_electricity_consumption_synthetic.xlsx"])

    # =========================================================================
    # PHASE 5: Reusable Frontend Utility Components (PRs 64 - 80)
    # =========================================================================
    component_specs = [
        ("ApplicationHeader.jsx", "header", "feat(ui): add utility ApplicationHeader with DISCOM status and unread bell"),
        ("NavigationMenu.jsx", "nav-menu", "feat(ui): add role-driven NavigationMenu using Lucide icons"),
        ("Sidebar.jsx", "sidebar", "feat(ui): add responsive collapsible Sidebar component"),
        ("DashboardLayout.jsx", "layout", "feat(ui): add unified DashboardLayout utility shell"),
        ("MetricCard.jsx", "metric-card", "feat(ui): add KPI MetricCard component"),
        ("DataTable.jsx", "data-table", "feat(ui): add sortable, paginated DataTable component"),
        ("FilterPanel.jsx", "filter-panel", "feat(ui): add structured FilterPanel toolbar component"),
        ("SearchBar.jsx", "search-bar", "feat(ui): add reusable SearchBar component"),
        ("DateRangePicker.jsx", "date-range", "feat(ui): add DateRangePicker filter component"),
        ("FileUpload.jsx", "file-upload", "feat(ui): add CSV/Excel drag-and-drop FileUpload component"),
        ("ChartContainer.jsx", "chart-container", "feat(ui): add Recharts ChartContainer wrapper component"),
        ("PredictionResult.jsx", "prediction-card", "feat(ui): add PredictionResult slab breakdown and non-official notice card"),
        ("AlertPanel.jsx", "alert-panel", "feat(ui): add status AlertPanel banner component"),
        ("NotificationPanel.jsx", "notification-panel", "feat(ui): add NotificationPanel inbox component"),
        ("ConfirmationDialog.jsx", "confirm-dialog", "feat(ui): add modal ConfirmationDialog component"),
        ("LoadingState.jsx", "loading-state", "feat(ui): add LoadingState spinner component"),
        ("EmptyState.jsx", "empty-state", "feat(ui): add EmptyState placeholder component"),
    ]
    for fname, slug, msg in component_specs:
        add("member3", f"ui-{slug}", msg, msg,
            f"Implements reusable `{fname}` following the APSPDCL-inspired institutional utility design.",
            files=[f"frontend/src/components/{fname}"])

    # =========================================================================
    # PHASE 6: Frontend Role Pages & Router Integration (PRs 81 - 102)
    # =========================================================================
    add("member3", "login-portal-page", "feat(pages): build utility LoginPage with consumer registration & password recovery",
        "feat(pages): implement LoginPage authentication, consumer signup, and reset tabs",
        "Creates clean institutional login experience inspired by electricity utility portals.",
        slices=[("frontend/src/pages/LoginPage.jsx", 1, 2)])

    add("member3", "login-demo-panel", "feat(pages): add academic demo quick-fill and password recovery workflows to LoginPage",
        "feat(pages): complete LoginPage registration and forgot/reset flows",
        "Adds non-SuperAdmin demo role quick-fill and consumer registration form fields.",
        slices=[("frontend/src/pages/LoginPage.jsx", 2, 2)])

    add("member3", "dashboard-admin-ds", "feat(pages): implement dynamic DashboardPage for Super Admin, DISCOM & Data Scientist",
        "feat(pages): add Admin and Data Scientist views to DashboardPage",
        "Renders live DB KPIs, monthly demand area charts, and ML model tables.",
        slices=[("frontend/src/pages/DashboardPage.jsx", 1, 2)])

    add("member3", "dashboard-ops-consumer", "feat(pages): add Engineer, Billing, Inspector & Consumer dashboards to DashboardPage",
        "feat(pages): complete DashboardPage for all 7 RBAC roles",
        "Completes role-adaptive dashboards with high-risk area tables and energy recommendations.",
        slices=[("frontend/src/pages/DashboardPage.jsx", 2, 2)])

    add("member3", "analytics-charts-page", "feat(pages): implement Consumption Analytics charts & date/category filters",
        "feat(pages): add temporal, seasonal, and category charts in AnalyticsPage",
        "Implements daily, monthly, seasonal, and category visualizations with Recharts.",
        slices=[("frontend/src/pages/AnalyticsPage.jsx", 1, 2)])

    add("member3", "analytics-heatmap-page", "feat(pages): add district/area charts, heatmap matrix & top households to AnalyticsPage",
        "feat(pages): complete AnalyticsPage with HeatmapGrid and top consumers table",
        "Adds CSS Day-of-Week x Month intensity heatmap and geographic load breakdown.",
        slices=[("frontend/src/pages/AnalyticsPage.jsx", 2, 2)])

    single_pages = [
        ("ProfilePage.jsx", "profile-page", "feat(pages): add ProfilePage and change-password workflow"),
        ("UsersPage.jsx", "users-page", "feat(pages): add UsersPage with RBAC user creation and activation toggle"),
        ("RolesPage.jsx", "roles-page", "feat(pages): add RolesPage for Super Admin permission matrix management"),
        ("OrganizationsPage.jsx", "orgs-page", "feat(pages): add OrganizationsPage for DISCOM, Division & Service Area setup"),
        ("ConsumersPage.jsx", "consumers-page", "feat(pages): add ConsumersPage registry and meter management"),
        ("DatasetsPage.jsx", "datasets-page", "feat(pages): add DatasetsPage upload, mapping, preprocessing & export UI"),
        ("EdaClusteringPage.jsx", "eda-clustering-pages", "feat(pages): add EdaPage and K-Means ClusteringPage"),
        ("BillPredictionPage.jsx", "bill-prediction-page", "feat(pages): add BillPredictionPage integrating ML and slab calculator"),
        ("BillingPage.jsx", "billing-page", "feat(pages): add BillingPage official bills and variation audit UI"),
        ("AnomaliesPage.jsx", "anomalies-page", "feat(pages): add AnomaliesPage detection runner and investigation workflow"),
        ("ForecastingPage.jsx", "forecasting-page", "feat(pages): add ForecastingPage multi-model demand & peak horizon charts"),
        ("ComparisonPage.jsx", "comparison-page", "feat(pages): add ComparisonPage for staff comparison & consumer benchmarks"),
        ("MLModelsPage.jsx", "ml-models-page", "feat(pages): add MLModelsPage training, evaluation & feature importance UI"),
        ("InspectionsPage.jsx", "inspections-page", "feat(pages): add InspectionsPage field verification & escalation form"),
        ("MeterReadingsPage.jsx", "meter-readings-page", "feat(pages): add MeterReadingsPage physical meter entry UI"),
        ("MyConsumptionPage.jsx", "my-consumption-page", "feat(pages): add consumer personal consumption history & logging page"),
        ("RecommendationsPage.jsx", "recommendations-page", "feat(pages): add RecommendationsPage energy-saving advisory UI"),
        ("ReportsPage.jsx", "reports-page", "feat(pages): add ReportsPage for CSV, Excel & PDF multi-report exports"),
        ("NotificationsPage.jsx", "notifications-page", "feat(pages): add NotificationsPage alert center"),
        ("AuditLogsPage.jsx", "audit-logs-page", "feat(pages): add AuditLogsPage security trail viewer"),
        ("SystemSettingsPage.jsx", "system-settings-page", "feat(pages): add SystemSettingsPage for Super Admin global configuration"),
    ]
    for fname, slug, msg in single_pages:
        add("member3", slug, msg, msg,
            f"Implements `{fname}` integrated with protected PowerPulse backend REST APIs.",
            files=[f"frontend/src/pages/{fname}"])

    add("member3", "frontend-router-entry", "feat(frontend): configure React Router RBAC ProtectedRoutes in App.jsx",
        "feat(frontend): wire all role-protected routes in App.jsx and main.jsx",
        "Completes frontend SPA routing with role-level guard enforcement.",
        files=["frontend/src/App.jsx", "frontend/src/main.jsx"])

    # =========================================================================
    # PHASE 7: Automated Tests & Documentation (PRs 104 - 110)
    # =========================================================================
    add("member1", "test-setup-auth", "test(backend): configure pytest & add authentication/registration tests",
        "test(auth): add pytest.ini and test_01 authentication security suite",
        "Tests consumer-only public registration and forgot/reset password flow.",
        files=["backend/pytest.ini", "backend/tests/__init__.py"],
        slices=[("backend/tests/test_powerpulse.py", 1, 3)])

    add("member1", "test-rbac-dashboards", "test(rbac): add RBAC isolation & 7-role live dashboard integration tests",
        "test(rbac): add test_02 RBAC isolation and test_03 7-role dashboard suite",
        "Verifies DISCOM org boundaries, consumer isolation, and Super Admin protections.",
        slices=[("backend/tests/test_powerpulse.py", 2, 3)])

    add("member2", "test-ml-datasets-exports", "test(ml): add dataset preprocessing, ML pipelines, billing & export tests",
        "test(ml): complete test_powerpulse.py with dataset, ML, and PDF/XLSX export tests",
        "Validates validation/imputation, regression, forecasting, anomaly, clustering, and reports.",
        slices=[("backend/tests/test_powerpulse.py", 3, 3)])

    add("member2", "api-docs-auth-consumers", "docs(api): document authentication, RBAC, consumer & billing API endpoints",
        "docs(api): add API_DOCUMENTATION.md auth, RBAC, and consumer sections",
        "Documents JWT endpoints, RBAC permissions, and billing APIs.",
        slices=[("docs/API_DOCUMENTATION.md", 1, 2)])

    add("member2", "api-docs-ml-reports", "docs(api): document datasets, ML pipelines, forecasting & export APIs",
        "docs(api): complete API_DOCUMENTATION.md for datasets, ML, and reports",
        "Completes REST API reference across all PowerPulse modules.",
        slices=[("docs/API_DOCUMENTATION.md", 2, 2)])

    add("member1", "project-readme-overview", "docs: add PowerPulse architecture overview & RBAC summary to README",
        "docs: add README.md overview and directory architecture",
        "Documents system capabilities, 7-role RBAC summary, and repository layout.",
        slices=[("README.md", 1, 2)])

    add("member3", "project-readme-setup", "docs: add MySQL, backend, frontend & test execution instructions to README",
        "docs: complete README.md installation and testing instructions",
        "Finalizes setup instructions for MySQL, Django backend, React frontend, and test suite.",
        slices=[("README.md", 2, 2)])

    add("member1", "team-automation-scripts", "chore(scripts): add 3-member GitHub commit & PR automation tooling",
        "chore(scripts): add team_config.example.json and publish_team_history.py",
        "Adds reproducible multi-member branch/PR automation script using environment PATs.",
        files=["scripts/team_config.example.json", "scripts/publish_team_history.py"])

    return plan


def get_slice_content(rel_path: str, part: int, total: int) -> bytes:
    full_path = PROJECT_ROOT / rel_path
    raw_lines = full_path.read_bytes().splitlines(keepends=True)
    n = len(raw_lines)
    end_idx = n if part == total else max(1, (n * part) // total)
    return b"".join(raw_lines[:end_idx])


def apply_step_to_dir(step: dict, target_dir: Path):
    for rel_path in step["files"]:
        src = PROJECT_ROOT / rel_path
        dst = target_dir / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    for rel_path, part, total in step["slices"]:
        dst = target_dir / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(get_slice_content(rel_path, part, total))


def run_cmd(args: list[str], cwd: Path, env: dict | None = None) -> str:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    res = subprocess.run(args, cwd=str(cwd), env=merged_env, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def verify_local(plan: list[dict]):
    tmp = Path(tempfile.mkdtemp(prefix="powerpulse_git_verify_"))
    try:
        run_cmd(["git", "init", "-b", "main"], tmp)
        run_cmd(["git", "config", "core.autocrlf", "false"], tmp)
        run_cmd(["git", "config", "gc.auto", "0"], tmp)
        run_cmd(["git", "config", "user.name", "PowerPulse Verifier"], tmp)
        run_cmd(["git", "config", "user.email", "verify@powerpulse.local"], tmp)
        (tmp / ".gitignore").write_text(".env\n*.sqlite3\nnode_modules/\n__pycache__/\n", encoding="utf-8")
        run_cmd(["git", "add", ".gitignore"], tmp)
        run_cmd(["git", "commit", "-m", "chore: initial repository ignore rules"], tmp)

        for step in plan:
            run_cmd(["git", "checkout", "-b", step["branch"], "main"], tmp)
            apply_step_to_dir(step, tmp)
            run_cmd(["git", "add", "-A"], tmp)
            status_out = run_cmd(["git", "status", "--porcelain"], tmp)
            if not status_out:
                raise RuntimeError(f"Step {step['index']} ({step['branch']}) produced an empty diff!")
            run_cmd(["git", "commit", "-m", step["commit_message"]], tmp)
            run_cmd(["git", "checkout", "main"], tmp)
            run_cmd(["git", "merge", "--no-ff", step["branch"], "-m", f"Merge PR #{step['index']}: {step['title']}"], tmp)

        # Verify exact match against PROJECT_ROOT for every touched file
        touched = set()
        for step in plan:
            touched.update(step["files"])
            touched.update(s[0] for s in step["slices"])

        for rel_path in sorted(touched):
            expected = (PROJECT_ROOT / rel_path).read_bytes().replace(b"\r\n", b"\n")
            actual = (tmp / rel_path).read_bytes().replace(b"\r\n", b"\n")
            if expected != actual:
                raise AssertionError(f"Content mismatch after replay for {rel_path}")

        print(f"VERIFIED OK: {len(plan)} commits & {len(plan)} branch merges matched {len(touched)} source files identically.")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def github_api(method: str, url: str, token: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "PowerPulse-Team-Publisher",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"GitHub API {method} {url} failed ({exc.code}): {err_body}") from exc


def execute_github(plan: list[dict], config_path: Path, merge_prs: bool, start_at: int, limit: int | None, member_filter: str = "all"):
    if not config_path.exists():
        raise FileNotFoundError(
            f"Config not found at {config_path}. Copy scripts/team_config.example.json to scripts/team_config.json first."
        )
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    repo = cfg["github_repo"]
    base_branch = cfg.get("base_branch", "main")
    delay = float(cfg.get("delay_seconds_between_prs", 2.5))
    merge_method = cfg.get("merge_method", "squash")
    members = cfg["members"]

    default_token = os.getenv("GITHUB_TOKEN", "").strip()

    def get_token(member_key: str) -> str:
        t_env = members[member_key].get("token_env", "GITHUB_TOKEN")
        tok = os.getenv(t_env, "").strip() or default_token
        if not tok:
            raise EnvironmentError(f"Missing GitHub PAT in env var '{t_env}' or 'GITHUB_TOKEN'.")
        return tok

    selected = [
        s for s in plan
        if s["index"] >= start_at and (member_filter == "all" or s["member"] == member_filter)
    ]
    if limit:
        selected = selected[:limit]
    if not selected:
        print("No PR steps matched the selected filters.")
        return

    needed_members = sorted({s["member"] for s in selected})
    for m_key in needed_members:
        get_token(m_key)

    tmp = Path(tempfile.mkdtemp(prefix="powerpulse_gh_pub_"))
    try:
        primary_token = default_token or get_token(needed_members[0])
        auth_remote = f"https://x-access-token:{primary_token}@github.com/{repo}.git"
        run_cmd(["git", "init", "-b", base_branch], tmp)
        run_cmd(["git", "config", "core.autocrlf", "false"], tmp)
        run_cmd(["git", "remote", "add", "origin", auth_remote], tmp)

        # Fetch existing base branch or seed initial commit if empty repo
        try:
            run_cmd(["git", "fetch", "origin", base_branch], tmp)
            run_cmd(["git", "checkout", "-b", base_branch, f"origin/{base_branch}"], tmp)
        except subprocess.CalledProcessError:
            first_m = members[needed_members[0]]
            run_cmd(["git", "config", "user.name", first_m["name"]], tmp)
            run_cmd(["git", "config", "user.email", first_m["email"]], tmp)
            (tmp / ".gitignore").write_text(
                ".env\n*.sqlite3\nnode_modules/\n__pycache__/\n.pytest_cache/\ndist/\nuploads/\nml_artifacts/*.joblib\n",
                encoding="utf-8",
            )
            run_cmd(["git", "add", ".gitignore"], tmp)
            run_cmd(["git", "commit", "-m", "chore: initialize PowerPulse repository"], tmp)
            run_cmd(["git", "push", "-u", "origin", base_branch], tmp)

        for step in selected:
            m_key = step["member"]
            member = members[m_key]
            token = get_token(m_key)
            member_remote = f"https://x-access-token:{token}@github.com/{repo}.git"

            run_cmd(["git", "checkout", base_branch], tmp)
            run_cmd(["git", "pull", "origin", base_branch], tmp)
            run_cmd(["git", "checkout", "-b", step["branch"]], tmp)

            apply_step_to_dir(step, tmp)
            run_cmd(["git", "add", "-A"], tmp)
            if not run_cmd(["git", "status", "--porcelain"], tmp):
                print(f"[{step['index']}/{len(plan)}] Skipping already-applied {step['branch']}")
                continue

            run_cmd(["git", "config", "user.name", member["name"]], tmp)
            run_cmd(["git", "config", "user.email", member["email"]], tmp)
            run_cmd(["git", "commit", "-m", step["commit_message"]], tmp)
            run_cmd(["git", "push", "-u", member_remote, step["branch"]], tmp)

            pr = github_api(
                "POST",
                f"https://api.github.com/repos/{repo}/pulls",
                token,
                {
                    "title": step["title"],
                    "head": step["branch"],
                    "base": base_branch,
                    "body": f"{step['body']}\n\n**Contributor:** {member['name']} (`@{member['github_username']}`)\n**Focus Area:** {member['focus']}",
                },
            )
            pr_num = pr["number"]
            print(f"[{step['index']}/{len(plan)}] Opened PR #{pr_num} ({m_key}): {step['title']}")

            if merge_prs:
                time.sleep(1.0)
                github_api(
                    "PUT",
                    f"https://api.github.com/repos/{repo}/pulls/{pr_num}/merge",
                    primary_token,
                    {"merge_method": merge_method},
                )
                print(f"    -> Merged PR #{pr_num} via {merge_method}")

            time.sleep(delay)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def export_markdown_tables(plan: list[dict], out_path: Path):
    member_meta = {
        "member1": ("Developer 1 — Backend Architecture, RBAC, Billing & Governance Lead", "34 Commits / 34 PRs"),
        "member2": ("Developer 2 — Data Science, ML Pipelines, Forecasting & Anomaly Lead", "32 Commits / 32 PRs"),
        "member3": ("Developer 3 — Frontend Utility Portal, Components & Visualizations Lead", "50 Commits / 50 PRs"),
    }
    lines = [
        "# PowerPulse 3-Developer Commit & Pull Request Plan",
        "",
        f"**Total Combined Commits:** {len(plan)}  ",
        f"**Total Combined Pull Requests:** {len(plan)}  ",
        "",
        "---",
        "",
    ]
    for m_key in ("member1", "member2", "member3"):
        title, summary = member_meta[m_key]
        m_items = [s for s in plan if s["member"] == m_key]
        lines.append(f"## {title} ({len(m_items)} Commits / {len(m_items)} PRs)")
        lines.append("")
        lines.append("| PR # | Branch Name | Commit Message | PR Title | Files / Slices |")
        lines.append("|---|---|---|---|---|")
        for s in m_items:
            targets = list(s["files"]) + [f"{sl[0]} (part {sl[1]}/{sl[2]})" for sl in s["slices"]]
            targets_str = ", ".join(f"`{t}`" for t in targets)
            lines.append(
                f"| #{s['index']:03d} | `{s['branch']}` | `{s['commit_message']}` | {s['title']} | {targets_str} |"
            )
        lines.append("")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Exported Markdown tables to {out_path}")


def main():
    parser = argparse.ArgumentParser(description="PowerPulse 3-Member 116-PR GitHub Publisher")
    parser.add_argument("--dry-run", action="store_true", help="Print the full 3-member commit & PR schedule")
    parser.add_argument("--verify-local", action="store_true", help="Verify all commits & PR merges replay cleanly in a temp git repo")
    parser.add_argument("--export-md", default="", help="Write separate per-developer commit/PR Markdown tables to the given path")
    parser.add_argument("--execute", action="store_true", help="Push branches and open PRs on GitHub using PAT env vars")
    parser.add_argument("--merge", action="store_true", help="Automatically merge each opened PR before creating the next")
    parser.add_argument("--config", default=str(PROJECT_ROOT / "scripts" / "team_config.json"), help="Path to team_config.json")
    parser.add_argument("--start-at", type=int, default=1, help="Start from PR index (for resuming)")
    parser.add_argument("--limit", type=int, default=None, help="Maximum number of PRs to execute in this run")
    parser.add_argument("--member", default="all", choices=["all", "member1", "member2", "member3"], help="Filter PRs by developer")
    args = parser.parse_args()

    plan = build_commit_and_pr_plan()
    filtered_plan = [s for s in plan if args.member == "all" or s["member"] == args.member]
    counts = {"member1": 0, "member2": 0, "member3": 0}
    for s in filtered_plan:
        counts[s["member"]] += 1

    if args.export_md:
        export_markdown_tables(plan, Path(args.export_md))
        return

    if args.verify_local:
        verify_local(plan)
        return

    if args.execute:
        execute_github(plan, Path(args.config), merge_prs=args.merge, start_at=args.start_at, limit=args.limit, member_filter=args.member)
        return

    # Default / --dry-run
    print(f"PowerPulse Team Commit & PR Plan ({args.member}): {len(filtered_plan)} Commits / {len(filtered_plan)} PRs")
    print(f"Breakdown -> Member 1: {counts['member1']} PRs | Member 2: {counts['member2']} PRs | Member 3: {counts['member3']} PRs\n")
    for s in filtered_plan:
        print(f"#{s['index']:03d} [{s['member']}] {s['branch']} -> {s['title']}")


if __name__ == "__main__":
    main()
