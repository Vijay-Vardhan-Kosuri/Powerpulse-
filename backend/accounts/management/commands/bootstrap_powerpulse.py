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
        )
        area_4, _ = ServiceArea.objects.get_or_create(
            organization=tsspdcl, code="SA-HYD-01",
            defaults={"division": div_hyd, "name": "Banjara Hills Residential Sector", "substation_name": "33/11kV Banjara", "feeder_code": "FDR-BH01", "pincode": "500034", "peak_capacity_kw": 5500},
        )

        # 2. Tariffs
        for org in (apspdcl, tsspdcl):
            for cat, slabs in DEFAULT_SLABS_BY_CATEGORY.items():
                TariffConfiguration.objects.get_or_create(
                    organization=org,
                    consumer_category=cat,
                    name=f"{org.code} {cat.title()} Tariff FY26",
                    defaults={
                        "effective_from": date(2026, 1, 1),
                        "fixed_charge": 75.0 if cat == "RESIDENTIAL" else 220.0,
                        "tax_percent": 5.0,
                        "subsidy_units_limit": 50.0 if cat == "RESIDENTIAL" else 0.0,
                        "subsidy_rate_per_kwh": 1.5 if cat == "RESIDENTIAL" else 0.0,
                        "additional_duty_per_kwh": 0.15,
                        "slabs": slabs,
                    },
                )

        # 3. Demo Users for all remaining 6 RBAC roles
        roles = {r.code: r for r in Role.objects.all()}
        demo_users_spec = [
            ("discom_admin", "discom.admin@apspdcl.demo.in", "Discom@2026", "Arjun", "Reddy", RoleCodes.DISCOM_ADMIN, apspdcl, div_tpt, None),
            ("data_scientist", "ml.analyst@powerpulse.demo.in", "Analyst@2026", "Priya", "Sharma", RoleCodes.DATA_SCIENTIST, None, None, None),
            ("grid_engineer", "engineer@apspdcl.demo.in", "Engineer@2026", "Karthik", "Varma", RoleCodes.ELECTRICAL_ENGINEER, apspdcl, div_tpt, area_1),
            ("billing_officer", "billing@apspdcl.demo.in", "Billing@2026", "Meena", "Kumari", RoleCodes.BILLING_OFFICER, apspdcl, div_tpt, None),
            ("field_inspector", "inspector@apspdcl.demo.in", "Inspector@2026", "Suresh", "Babu", RoleCodes.FIELD_INSPECTOR, apspdcl, div_tpt, area_1),
            ("consumer_demo", "consumer1@demo.in", "Consumer@2026", "Ananya", "Naidu", RoleCodes.ELECTRICITY_CONSUMER, apspdcl, div_tpt, area_1),
        ]
        created_users = {}
        for uname, email, pwd, fn, ln, rcode, org, div, sa in demo_users_spec:
            u, created = User.objects.get_or_create(
                username=uname,
                defaults={
                    "email": email,
                    "first_name": fn,
                    "last_name": ln,
                    "role": roles[rcode],
                    "organization": org,
                    "assigned_division": div,
                    "assigned_service_area": sa,
                    "employee_code": f"EMP-{rcode[:4]}-01" if rcode != RoleCodes.ELECTRICITY_CONSUMER else "",
                },
            )
            if created:
                u.set_password(pwd)
                u.save()
            created_users[uname] = u

        # 4. 32 Synthetic/Demo Consumers & Meters
        profiles = [
            ("RESIDENTIAL", "2BHK", 9.0, 3.0, 4),
            ("RESIDENTIAL", "3BHK", 14.5, 5.0, 5),
            ("RESIDENTIAL", "1BHK", 5.2, 2.0, 2),
            ("RESIDENTIAL", "INDEPENDENT_HOUSE", 18.0, 6.0, 6),
            ("COMMERCIAL", "SHOP", 34.0, 10.0, 3),
            ("COMMERCIAL", "OFFICE", 52.0, 15.0, 8),
            ("INDUSTRIAL", "SMALL_INDUSTRY", 115.0, 25.0, 12),
            ("AGRICULTURAL", "PUMP_SET", 24.0, 7.5, 2),
        ]

        consumers_list = []
        for idx in range(1, 33):
            org = apspdcl if idx <= 24 else tsspdcl
            if org == tsspdcl:
                div, sa = div_hyd, area_4
            elif idx % 3 == 0:
                div, sa = div_vja, area_3
            elif idx % 4 == 0:
                div, sa = div_tpt, area_2
            else:
                div, sa = div_tpt, area_1

            cat, htype, base_kwh, load_kw, hsize = profiles[(idx - 1) % len(profiles)]
            cid = f"{org.code}-{1000 + idx}"
            linked_user = created_users["consumer_demo"] if idx == 1 else None
            c_name = "Ananya Naidu (Demo Household)" if idx == 1 else f"Synthetic Consumer #{idx:02d}"
            consumer, _ = Consumer.objects.get_or_create(
                consumer_id=cid,
                defaults={
                    "user": linked_user,
                    "organization": org,
                    "division": div,
                    "service_area": sa,
                    "full_name": c_name,
                    "category": cat,
                    "household_type": htype,
                    "sanctioned_load_kw": load_kw,
                    "household_size": hsize,
                    "state": org.state,
                    "district": div.district,
                    "address": f"Plot {idx * 3}, {sa.name}, {div.district}",
                    "is_synthetic_demo": True,
                },
            )
            meter, _ = ElectricityMeter.objects.get_or_create(
                meter_id=f"MTR-{cid}",
                defaults={"consumer": consumer, "meter_type": "SMART", "phase": "THREE_PHASE" if load_kw >= 10 else "SINGLE_PHASE"},
            )
            consumers_list.append((consumer, meter, base_kwh))

        # 5. Generate 180 days of realistic daily consumption records (~5,760 rows)
        end_d = date.today()
        start_d = end_d - timedelta(days=179)
        records_bulk = []
        csv_export_rows = []
        peak_hours = [9, 10, 19, 20, 21]
        offpeak_hours = [13, 14, 15, 23]

        for consumer, meter, base_kwh in consumers_list:
            # Personalize multiplier per consumer
            personal_factor = rng.uniform(0.82, 1.25)
            for day_offset in range(180):
                d = start_d + timedelta(days=day_offset)
                # Seasonal temperature wave (India summer peak Apr-Jun)
                temp_c = 28.0 + 7.5 * math.sin(2 * math.pi * (d.timetuple().tm_yday - 60) / 365.0) + rng.uniform(-1.5, 1.5)
                humidity = 58.0 + 16.0 * math.sin(2 * math.pi * (d.timetuple().tm_yday - 160) / 365.0) + rng.uniform(-4.0, 4.0)
                weekend_mult = 1.12 if (d.weekday() >= 5 and consumer.category == "RESIDENTIAL") else (0.78 if d.weekday() >= 5 and consumer.category == "INDUSTRIAL" else 1.0)
                temp_mult = 1.0 + max(0.0, (temp_c - 27.0) * 0.025)
                daily_kwh = base_kwh * personal_factor * weekend_mult * temp_mult * rng.uniform(0.88, 1.12)

                # Inject realistic synthetic anomalies on select recent days
                if consumer.consumer_id in ("APSPDCL-1001", "APSPDCL-1004", "APSPDCL-1009", "TSSPDCL-1026") and day_offset in (162, 174):
                    daily_kwh *= 2.85  # Sudden spike
                elif consumer.consumer_id in ("APSPDCL-1003", "APSPDCL-1012") and day_offset == 170:
                    daily_kwh = 0.02  # Sudden meter drop-off

                is_peak = (day_offset % 3 != 0)
                hr = rng.choice(peak_hours if is_peak else offpeak_hours)
                r_time = time(hr, 0)
                tariff = 5.4 if consumer.category == "RESIDENTIAL" else (7.8 if consumer.category == "COMMERCIAL" else 7.2)

                records_bulk.append(
                    ConsumptionRecord(
                        consumer=consumer,
                        meter=meter,
                        reading_date=d,
                        reading_time=r_time,
                        consumption_kwh=round(daily_kwh, 2),
                        tariff_rate=tariff,
                        estimated_cost=round(daily_kwh * tariff, 2),
                        temperature_c=round(temp_c, 1),
                        humidity_pct=round(max(25.0, min(95.0, humidity)), 1),
                        day_of_week=d.weekday(),
                        is_weekend=d.weekday() >= 5,
                        month=d.month,
                        year=d.year,
                        is_peak_hour=is_peak,
                        is_synthetic_demo=True,
                    )
                )
                if day_offset >= 120:
                    csv_export_rows.append({
                        "Consumer ID": consumer.consumer_id,
                        "Meter ID": meter.meter_id,
                        "Date": str(d),
                        "Time": r_time.strftime("%H:%M"),
                        "State": consumer.state,
                        "District": consumer.district,
                        "Service Area": consumer.service_area.name if consumer.service_area else "",
                        "Consumer Category": consumer.category,
                        "Household Type": consumer.household_type,
                        "Electricity Consumption (kWh)": round(daily_kwh, 2),
                        "Electricity Tariff": tariff,
                        "Temperature": round(temp_c, 1),
                        "Humidity": round(max(25.0, min(95.0, humidity)), 1),
                        "Day of Week": d.weekday(),
                        "Month": d.month,
                        "Year": d.year,
                    })

        ConsumptionRecord.objects.bulk_create(records_bulk, batch_size=1000)

        # Save sample synthetic datasets in /datasets
        ds_dir = Path(settings.BASE_DIR).parent / "datasets"
        ds_dir.mkdir(parents=True, exist_ok=True)
        sample_df = pd.DataFrame(csv_export_rows)
        sample_df.to_csv(ds_dir / "sample_electricity_consumption_synthetic.csv", index=False)
        sample_df.head(400).to_excel(ds_dir / "sample_electricity_consumption_synthetic.xlsx", index=False, engine="openpyxl")

        # 6. Official Billing Records for recent 2 complete months
        prev_m1 = (end_d.replace(day=1) - timedelta(days=1))
        prev_m2 = (prev_m1.replace(day=1) - timedelta(days=1))
        for consumer, _, _ in consumers_list:
            tariff_cfg = TariffConfiguration.objects.filter(
                organization=consumer.organization, consumer_category=consumer.category
            ).first()
            prev_amt = None
            for target_d in (prev_m2, prev_m1):
                units = sum(
                    ConsumptionRecord.objects.filter(
                        consumer=consumer, year=target_d.year, month=target_d.month
                    ).values_list("consumption_kwh", flat=True)
                )
                if units <= 0:
                    continue
                calc = calculate_slab_bill(units, tariff=tariff_cfg, category=consumer.category)
                is_anom = bool(prev_amt and prev_amt > 0 and abs((calc["total_amount"] - prev_amt) / prev_amt) >= 0.35)
                BillingRecord.objects.create(
                    bill_number=f"BILL-{consumer.consumer_id}-{target_d.year}{target_d.month:02d}",
                    consumer=consumer,
                    organization=consumer.organization,
                    tariff_config=tariff_cfg,
                    billing_month=target_d.month,
                    billing_year=target_d.year,
                    total_units_kwh=calc["total_units_kwh"],
                    energy_charges=calc["energy_charges"],
                    fixed_charges=calc["fixed_charges"],
                    additional_charges=calc["additional_charges"],
                    subsidy_amount=calc["subsidy_amount"],
                    tax_amount=calc["tax_amount"],
                    total_amount=calc["total_amount"],
                    previous_bill_amount=prev_amt,
                    slab_breakdown=calc["slab_breakdown"],
                    bill_type=BillingRecord.BillType.OFFICIAL_UTILITY_BILL,
                    status=BillingRecord.BillStatus.PAID if target_d == prev_m2 else BillingRecord.BillStatus.GENERATED,
                    is_anomalous_variation=is_anom,
                    variation_notes="High bill variation vs prior cycle" if is_anom else "",
                    is_synthetic_demo=True,
                    generated_by=super_admin,
                )
                prev_amt = calc["total_amount"]

        # 7. Run Real Baseline ML Pipelines on the Seeded Data
        full_df = get_scoped_consumption_dataframe(super_admin)

        # 7a. Bill prediction models (Linear Regression + Random Forest)
        for algo, is_prod in [("LINEAR_REGRESSION", False), ("RANDOM_FOREST", True)]:
            res = train_bill_prediction_model(full_df, algorithm=algo, version_tag="v1.0.0")
            ml_m, _ = MLModel.objects.get_or_create(
                task_type=MLModel.TaskType.BILL_PREDICTION,
                algorithm=res["algorithm"],
                defaults={"name": f"Bill Prediction - {res['algorithm'].replace('_', ' ').title()}", "created_by": super_admin},
            )
            mv = ModelVersion.objects.create(
                ml_model=ml_m,
                version_tag="v1.0.0",
                artifact_path=res["artifact_path"],
                feature_columns=res["feature_columns"],
                feature_importance=res["feature_importance"],
                training_sample_count=res["training_sample_count"],
                trained_by=super_admin,
                is_production=is_prod,
            )
            for mk, mval in res["metrics"].items():
                ModelEvaluationResult.objects.create(model_version=mv, metric_name=mk, metric_value=float(mval))

        # 7b. Demand Forecast
        fc_res = run_demand_forecast(full_df, algorithm="GRADIENT_BOOSTING", horizon_days=14, version_tag="v1.0.0")
        fc_model, _ = MLModel.objects.get_or_create(
            task_type=MLModel.TaskType.DEMAND_FORECASTING,
            algorithm="GRADIENT_BOOSTING",
            defaults={"name": "Power Demand Forecast - Gradient Boosting", "created_by": super_admin},
        )
        fc_mv = ModelVersion.objects.create(
            ml_model=fc_model,
            version_tag="v1.0.0",
            artifact_path=fc_res.get("artifact_path", ""),
            training_sample_count=fc_res["history_days"],
            trained_by=super_admin,
            is_production=True,
        )
        for mk, mval in fc_res["metrics"].items():
            ModelEvaluationResult.objects.create(model_version=fc_mv, metric_name=mk, metric_value=float(mval))
        peak_val = fc_res["peak_demand_forecast"]["predicted_demand_kwh"]
        ForecastResult.objects.bulk_create([
            ForecastResult(
                organization=apspdcl,
                model_version=fc_mv,
                horizon_type=ForecastResult.HorizonType.NEXT_7_DAYS,
                forecast_date=pt["forecast_date"],
                predicted_demand_kwh=pt["predicted_demand_kwh"],
                lower_bound_kwh=pt["lower_bound_kwh"],
                upper_bound_kwh=pt["upper_bound_kwh"],
                is_peak_period=(pt["predicted_demand_kwh"] >= peak_val * 0.95),
            )
            for pt in fc_res["forecast_series"]
        ])

        # 7c. Anomaly Detection
        an_res = detect_consumption_anomalies(full_df, method="ISOLATION_FOREST", contamination=0.04, version_tag="v1.0.0")
        an_model, _ = MLModel.objects.get_or_create(
            task_type=MLModel.TaskType.ANOMALY_DETECTION,
            algorithm="ISOLATION_FOREST",
            defaults={"name": "Anomaly Detection - Isolation Forest", "created_by": super_admin},
        )
        an_mv = ModelVersion.objects.create(
            ml_model=an_model,
            version_tag="v1.0.0",
            artifact_path=an_res.get("artifact_path", ""),
            training_sample_count=an_res["total_records_analyzed"],
            trained_by=super_admin,
            is_production=True,
        )
        ModelEvaluationResult.objects.create(model_version=an_mv, metric_name="ANOMALY_RATE_PCT", metric_value=an_res["anomaly_rate_pct"])
        cmap = {c.consumer_id: c for c, _, _ in consumers_list}
        saved_anoms = []
        for item in an_res["anomalies"][:40]:
            cons = cmap.get(item["consumer_id"])
            if not cons:
                continue
            mtr = cons.meters.first()
            anom = AnomalyRecord.objects.create(
                consumer=cons,
                meter=mtr,
                consumption_record_id=item["record_id"],
                model_version=an_mv,
                detection_date=item["detection_date"],
                recorded_kwh=item["recorded_kwh"],
                expected_kwh=item["expected_kwh"],
                deviation_pct=item["deviation_pct"],
                anomaly_score=item["anomaly_score"],
                detection_method=item["detection_method"],
                risk_level=item["risk_level"],
                anomaly_type=item["anomaly_type"],
                investigation_status=AnomalyRecord.InvestigationStatus.OPEN,
                notes="Synthetic demo anomaly indicator awaiting verification.",
                is_synthetic_demo=True,
            )
            saved_anoms.append(anom)

        # Create 2 sample Inspection Assignments for Field Inspector
        inspector_user = created_users["field_inspector"]
        for anom in saved_anoms[:2]:
            InspectionReport.objects.create(
                anomaly_record=anom,
                consumer=anom.consumer,
                meter=anom.meter,
                inspector=inspector_user,
                assigned_by=created_users["discom_admin"],
                scheduled_date=date.today(),
                status=InspectionReport.StatusChoices.ASSIGNED,
                remarks="Verify physical meter reading and household appliance load.",
            )

        # 7d. K-Means Household Clustering
        cl_res = run_household_clustering(full_df, n_clusters=4, version_tag="v1.0.0")
        cl_model, _ = MLModel.objects.get_or_create(
            task_type=MLModel.TaskType.HOUSEHOLD_CLUSTERING,
            algorithm="KMEANS",
            defaults={"name": "Household Consumption K-Means Clustering", "created_by": super_admin},
        )
        cl_mv = ModelVersion.objects.create(
            ml_model=cl_model,
            version_tag="v1.0.0",
            artifact_path=cl_res["artifact_path"],
            training_sample_count=cl_res["consumer_count"],
            trained_by=super_admin,
            is_production=True,
        )
        ModelEvaluationResult.objects.create(model_version=cl_mv, metric_name="SILHOUETTE_SCORE", metric_value=cl_res["silhouette_score"])
        HouseholdClusterResult.objects.bulk_create([
            HouseholdClusterResult(
                consumer=cmap[a["consumer_id"]],
                model_version=cl_mv,
                cluster_id=a["cluster_id"],
                cluster_label=a["cluster_label"],
                avg_daily_kwh=a["avg_daily_kwh"],
                peak_ratio=a["peak_ratio"],
                variance_score=a["variance_score"],
                seasonal_index=a["seasonal_index"],
            )
            for a in cl_res["assignments"]
            if a["consumer_id"] in cmap
        ])

        # 7e. Energy Recommendations for demo consumer
        demo_c = cmap.get("APSPDCL-1001")
        if demo_c:
            c_df = full_df[full_df["consumer_id"] == demo_c.consumer_id]
            peer_avg = float(full_df[full_df["consumer_category"] == demo_c.category]["consumption_kwh"].mean())
            for rec in generate_consumer_recommendations(c_df, peer_avg_daily_kwh=peer_avg, category=demo_c.category, has_open_anomaly=True):
                EnergyRecommendation.objects.create(consumer=demo_c, **rec)

        # 7f. Initial Notifications
        Notification.objects.create(
            recipient=created_users["consumer_demo"],
            organization=apspdcl,
            title="Abnormal Consumption Notice (Verification Recommended)",
            message="Recent meter usage on APSPDCL-1001 deviated significantly from your historical baseline. Please review your usage timeline.",
            notification_type=Notification.NotificationType.ANOMALY_ALERT,
            severity=Notification.Severity.WARNING,
        )
        Notification.objects.create(
            recipient=created_users["discom_admin"],
            organization=apspdcl,
            title="Peak Demand Forecast Advisory",
            message=f"Projected peak daily demand reaches {peak_val:.1f} kWh within the next 14-day horizon.",
            notification_type=Notification.NotificationType.PEAK_DEMAND,
            severity=Notification.Severity.INFO,
        )
