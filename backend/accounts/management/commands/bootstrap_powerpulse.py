"""Bootstrap PowerPulse RBAC, Super Admin (from env), and optional synthetic demo data."""
from datetime import date, time, timedelta
import math
import os
from pathlib import Path
import random
import uuid

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
import pandas as pd

from accounts.models import (
    AuditLog,
    OperationalDivision,
    Organization,
    Permission,
    Role,
    RoleCodes,
    RolePermission,
    ServiceArea,
    User,
)
from accounts.rbac import PERMISSION_CATALOG, ROLE_DEFAULT_PERMISSIONS, ROLE_DEFINITIONS
from analytics_ml.models import (
    AnomalyRecord,
    EnergyRecommendation,
    ForecastResult,
    HouseholdClusterResult,
    InspectionReport,
    MLModel,
    ModelEvaluationResult,
    ModelVersion,
    Notification,
    SystemConfiguration,
)
from analytics_ml.services import get_scoped_consumption_dataframe
from consumers.models import (
    BillingRecord,
    Consumer,
    ConsumptionRecord,
    ElectricityMeter,
    TariffConfiguration,
)
from consumers.services import DEFAULT_SLABS_BY_CATEGORY, calculate_slab_bill
from datascience.anomaly_detection import detect_consumption_anomalies
from datascience.bill_prediction import train_bill_prediction_model
from datascience.clustering import run_household_clustering
from datascience.demand_forecasting import run_demand_forecast
from datascience.recommendations import generate_consumer_recommendations


class Command(BaseCommand):
    help = "Initialize RBAC roles, permissions, Super Admin from env, and optional synthetic demo data."

    def add_arguments(self, parser):
        parser.add_argument(
            "--with-demo-data",
            action="store_true",
            help="Populate synthetic demo DISCOMs, consumers, consumption history, sample CSV/XLSX files, and baseline ML models.",
        )

    def handle(self, *args, **options):
        with transaction.atomic():
            self._init_rbac()
            super_admin = self._init_super_admin()
            self._init_system_configs(super_admin)

        self.stdout.write(self.style.SUCCESS("RBAC catalog and Super Admin initialized successfully."))

        if options.get("with_demo_data"):
            self._seed_demo_data(super_admin)
            self.stdout.write(self.style.SUCCESS("Synthetic/demo electricity data & baseline ML pipelines initialized."))

    def _init_rbac(self):
        perm_objs = {}
        for code, name, module, desc in PERMISSION_CATALOG:
            perm, _ = Permission.objects.update_or_create(
                code=code,
                defaults={"name": name, "module": module, "description": desc},
            )
            perm_objs[code] = perm

        for code, name, desc in ROLE_DEFINITIONS:
            role, _ = Role.objects.update_or_create(
                code=code,
                defaults={"name": name, "description": desc, "is_system_role": True, "is_active": True},
            )
            desired_codes = set(ROLE_DEFAULT_PERMISSIONS.get(code, []))
            existing_codes = set(
                RolePermission.objects.filter(role=role).values_list("permission__code", flat=True)
            )
            to_add = desired_codes - existing_codes
            RolePermission.objects.bulk_create([
                RolePermission(role=role, permission=perm_objs[c])
                for c in to_add
                if c in perm_objs
            ])

    def _init_super_admin(self) -> User:
        username = os.getenv("SUPERADMIN_USERNAME", "superadmin")
        email = os.getenv("SUPERADMIN_EMAIL", "superadmin@powerpulse.gov.in")
        password = os.getenv("SUPERADMIN_PASSWORD", "SuperAdmin@PowerPulse2026")
        sa_role = Role.objects.get(code=RoleCodes.SUPER_ADMIN)

        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "email": email,
                "first_name": "Platform",
                "last_name": "SuperAdmin",
                "role": sa_role,
                "is_staff": True,
                "is_superuser": True,
                "is_active": True,
            },
        )
        if created:
            user.set_password(password)
            user.save()
            AuditLog.objects.create(
                user=user,
                username_snapshot=user.username,
                role_snapshot=RoleCodes.SUPER_ADMIN,
                action="BOOTSTRAP_SUPER_ADMIN",
                resource_type="User",
                resource_id=str(user.id),
                details={"email": email},
            )
        return user

    def _init_system_configs(self, super_admin: User):
        defaults = [
            ("forecast_default_horizon_days", {"value": 7, "max_horizon_days": 30}, "Default power demand forecasting horizon in days."),
            ("anomaly_default_contamination", {"value": 0.05, "z_score_threshold": 2.6}, "Default anomaly sensitivity for Isolation Forest and Z-score pipelines."),
            ("bill_variation_alert_pct", {"value": 35.0}, "Percentage variation threshold flagging unusual monthly bill spikes or drops."),
            ("portal_branding", {"portal_name": "PowerPulse", "subtitle": "Electricity Consumption & Power Demand Intelligence System"}, "Portal branding configuration."),
        ]
        for key, val, desc in defaults:
            SystemConfiguration.objects.get_or_create(
                key=key,
                defaults={"value": val, "description": desc, "updated_by": super_admin},
            )

    def _seed_demo_data(self, super_admin: User):
        if Organization.objects.exists() and Consumer.objects.filter(is_synthetic_demo=True).count() >= 20:
            self.stdout.write("Demo data already present; skipping duplicate seed.")
            return

        rng = random.Random(2026)

        # 1. Organizations, Divisions, Service Areas
        apspdcl, _ = Organization.objects.get_or_create(
            code="APSPDCL",
            defaults={
                "name": "Southern Power Distribution Company Ltd. (APSPDCL)",
                "state": "Andhra Pradesh",
                "contact_email": "support@apspdcl.demo.in",
                "contact_phone": "1800-425-15533",
                "address": "Tirupati Corporate Circle, Andhra Pradesh",
            },
        )
        tsspdcl, _ = Organization.objects.get_or_create(
            code="TSSPDCL",
            defaults={
                "name": "Central Southern Power Distribution Ltd. (TSSPDCL)",
                "state": "Telangana",
                "contact_email": "care@tsspdcl.demo.in",
                "contact_phone": "1800-425-0028",
                "address": "Mint Compound, Hyderabad, Telangana",
            },
        )

        div_tpt, _ = OperationalDivision.objects.get_or_create(
            organization=apspdcl, code="DIV-TPT",
            defaults={"name": "Tirupati Urban Division", "district": "Tirupati", "head_name": "R. Venkata Rao"},
        )
        div_vja, _ = OperationalDivision.objects.get_or_create(
            organization=apspdcl, code="DIV-VJA",
            defaults={"name": "Vijayawada Metro Division", "district": "NTR", "head_name": "K. Lakshmi Narayana"},
        )
        div_hyd, _ = OperationalDivision.objects.get_or_create(
            organization=tsspdcl, code="DIV-HYD",
            defaults={"name": "Hyderabad South Division", "district": "Hyderabad", "head_name": "S. Madhavi"},
        )

        area_1, _ = ServiceArea.objects.get_or_create(
            organization=apspdcl, code="SA-TPT-01",
            defaults={"division": div_tpt, "name": "Tirupati Central Feeder", "substation_name": "33/11kV Tirupati Central", "feeder_code": "FDR-TC01", "pincode": "517501", "peak_capacity_kw": 4500},
        )
        area_2, _ = ServiceArea.objects.get_or_create(
            organization=apspdcl, code="SA-TPT-02",
            defaults={"division": div_tpt, "name": "Renigunta Industrial Zone", "substation_name": "132/33kV Renigunta", "feeder_code": "FDR-RN02", "pincode": "517520", "peak_capacity_kw": 8000},
        )
        area_3, _ = ServiceArea.objects.get_or_create(
            organization=apspdcl, code="SA-VJA-01",
            defaults={"division": div_vja, "name": "Benz Circle Commercial Belt", "substation_name": "33/11kV Patamata", "feeder_code": "FDR-BC03", "pincode": "520010", "peak_capacity_kw": 6200},
