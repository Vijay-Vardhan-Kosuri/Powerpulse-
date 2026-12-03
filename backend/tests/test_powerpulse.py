"""Comprehensive Automated Test Suite for PowerPulse (Django APITestCase)."""
from datetime import date, time, timedelta
from pathlib import Path
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import override_settings
import pandas as pd
from rest_framework.test import APIClient, APITestCase

from accounts.models import OperationalDivision, Organization, Role, RoleCodes, ServiceArea, User
from consumers.models import Consumer, ConsumptionRecord, ElectricityMeter
from consumers.services import calculate_slab_bill
from datascience.bill_prediction import train_bill_prediction_model
from datascience.clustering import run_household_clustering
from datascience.demand_forecasting import run_demand_forecast
from datascience.feature_engineering import InsufficientDataError
from datascience.preprocessing import preprocess_consumption_dataframe
from datascience.validation import validate_dataset


from copy import deepcopy
from django.conf import settings as django_settings

TEST_REST_FRAMEWORK = deepcopy(django_settings.REST_FRAMEWORK)
TEST_REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {
    "anon": "1000/minute",
    "user": "1000/minute",
    "auth_sensitive": "200/minute",
}

TEMP_DIR = Path(tempfile.mkdtemp(prefix="powerpulse_test_"))


@override_settings(
    ML_ARTIFACTS_DIR=TEMP_DIR / "ml_artifacts",
    UPLOAD_DIR=TEMP_DIR / "uploads",
    REST_FRAMEWORK=TEST_REST_FRAMEWORK,
)
class PowerPulseFullSystemTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        (TEMP_DIR / "ml_artifacts").mkdir(parents=True, exist_ok=True)
        (TEMP_DIR / "uploads").mkdir(parents=True, exist_ok=True)

        call_command("bootstrap_powerpulse")

        cls.org1 = Organization.objects.create(code="ORG1", name="DISCOM One", state="AP")
        cls.org2 = Organization.objects.create(code="ORG2", name="DISCOM Two", state="TS")
        cls.div1 = OperationalDivision.objects.create(organization=cls.org1, code="D1", name="Div 1", district="Tirupati")
        cls.div2 = OperationalDivision.objects.create(organization=cls.org2, code="D2", name="Div 2", district="Hyderabad")
        cls.sa1 = ServiceArea.objects.create(organization=cls.org1, division=cls.div1, code="SA1", name="Area 1")
        cls.sa2 = ServiceArea.objects.create(organization=cls.org2, division=cls.div2, code="SA2", name="Area 2")

        roles = {r.code: r for r in Role.objects.all()}

        def mk_user(username, role_code, org=None, sa=None):
            return User.objects.create_user(
                username=username,
                email=f"{username}@test.local",
                password="Password@123",
                role=roles[role_code],
                organization=org,
                assigned_service_area=sa,
            )

        cls.users = {
            "superadmin": User.objects.get(role__code=RoleCodes.SUPER_ADMIN),
            "discom1": mk_user("discom1", RoleCodes.DISCOM_ADMIN, cls.org1),
            "discom2": mk_user("discom2", RoleCodes.DISCOM_ADMIN, cls.org2),
            "scientist": mk_user("scientist1", RoleCodes.DATA_SCIENTIST),
            "engineer": mk_user("engineer1", RoleCodes.ELECTRICAL_ENGINEER, cls.org1, cls.sa1),
            "billing": mk_user("billing1", RoleCodes.BILLING_OFFICER, cls.org1),
            "inspector": mk_user("inspector1", RoleCodes.FIELD_INSPECTOR, cls.org1, cls.sa1),
            "consumer1": mk_user("consumer1", RoleCodes.ELECTRICITY_CONSUMER, cls.org1, cls.sa1),
            "consumer2": mk_user("consumer2", RoleCodes.ELECTRICITY_CONSUMER, cls.org2, cls.sa2),
        }

        cls.c1 = Consumer.objects.create(
            consumer_id="ORG1-101", user=cls.users["consumer1"], organization=cls.org1, division=cls.div1, service_area=cls.sa1,
            full_name="Consumer One", category="RESIDENTIAL", district="Tirupati", is_synthetic_demo=True,
        )
        cls.c2 = Consumer.objects.create(
            consumer_id="ORG2-201", user=cls.users["consumer2"], organization=cls.org2, division=cls.div2, service_area=cls.sa2,
            full_name="Consumer Two", category="RESIDENTIAL", district="Hyderabad", is_synthetic_demo=True,
        )
        cls.c3 = Consumer.objects.create(
            consumer_id="ORG1-102", organization=cls.org1, division=cls.div1, service_area=cls.sa1,
            full_name="Consumer Three", category="COMMERCIAL", district="Tirupati", is_synthetic_demo=True,
        )
        cls.c4 = Consumer.objects.create(
            consumer_id="ORG1-103", organization=cls.org1, division=cls.div1, service_area=cls.sa1,
            full_name="Consumer Four", category="RESIDENTIAL", district="Tirupati", is_synthetic_demo=True,
        )

        cls.m1 = ElectricityMeter.objects.create(meter_id="MTR-101", consumer=cls.c1)
        cls.m2 = ElectricityMeter.objects.create(meter_id="MTR-201", consumer=cls.c2)
        cls.m3 = ElectricityMeter.objects.create(meter_id="MTR-102", consumer=cls.c3)
        cls.m4 = ElectricityMeter.objects.create(meter_id="MTR-103", consumer=cls.c4)

        start = date(2026, 1, 1)
        bulk = []
        for c, m, base in [(cls.c1, cls.m1, 10.0), (cls.c2, cls.m2, 14.0), (cls.c3, cls.m3, 35.0), (cls.c4, cls.m4, 8.0)]:
            for i in range(100):
                d = start + timedelta(days=i)
                val = base + (i % 7) * 0.5
                if c == cls.c1 and i == 90:
                    val = 45.0
                bulk.append(
                    ConsumptionRecord(
                        consumer=c,
                        meter=m,
                        reading_date=d,
                        reading_time=time(19, 0),
                        consumption_kwh=val,
                        tariff_rate=5.5,
                        estimated_cost=round(val * 5.5, 2),
                        temperature_c=29.0 + (i % 5),
                        humidity_pct=55.0,
                        day_of_week=d.weekday(),
                        is_weekend=d.weekday() >= 5,
                        month=d.month,
                        year=d.year,
                        is_peak_hour=True,
                        is_synthetic_demo=True,
                    )
                )
        ConsumptionRecord.objects.bulk_create(bulk)

    def _auth_client(self, username, password="Password@123"):
        from django.core.cache import cache
        cache.clear()
        client = APIClient()
        res = client.post("/api/auth/login/", {"username": username, "password": password}, format="json")
        self.assertEqual(res.status_code, 200, res.content)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
        return client, res.data

    def test_01_authentication_and_public_registration_security(self):
        client = APIClient()
        reg_res = client.post(
            "/api/auth/register/",
            {
                "username": "new_household",
                "email": "new_household@test.local",
                "password": "StrongPassword@2026",
                "first_name": "Ravi",
                "organization_id": self.org1.id,
                "role": "SUPER_ADMIN",
            },
            format="json",
        )
        self.assertEqual(reg_res.status_code, 201)
        self.assertEqual(reg_res.data["user"]["role_code"], RoleCodes.ELECTRICITY_CONSUMER)

        forgot = client.post("/api/auth/forgot-password/", {"email": "new_household@test.local"}, format="json")
        self.assertEqual(forgot.status_code, 200)
        token = forgot.data["reset_token_preview"]

        reset = client.post(
            "/api/auth/reset-password/",
            {"token": token, "new_password": "ResetPassword@2026"},
            format="json",
        )
        self.assertEqual(reset.status_code, 200)

        login_res = client.post(
            "/api/auth/login/", {"username": "new_household", "password": "ResetPassword@2026"}, format="json"
        )
        self.assertEqual(login_res.status_code, 200)

    def test_02_rbac_permissions_and_isolation(self):
        c1_client, _ = self._auth_client("consumer1")
        cons_list = c1_client.get("/api/consumers/")
        self.assertEqual(cons_list.status_code, 200)
        returned_ids = [c["consumer_id"] for c in cons_list.data["results"]]
        self.assertEqual(returned_ids, ["ORG1-101"])

        self.assertEqual(c1_client.get("/api/audit-logs/").status_code, 403)
        self.assertEqual(c1_client.get("/api/users/").status_code, 403)
        self.assertEqual(
            c1_client.post("/api/ml/train-bill-model/", {"algorithm": "RANDOM_FOREST"}, format="json").status_code, 403
        )

        # Consumer benchmark comparison hides private individual households
        comp_res = c1_client.get("/api/analytics/household-comparison/")
        self.assertEqual(comp_res.status_code, 200)
        self.assertEqual(comp_res.data["mode"], "CONSUMER_BENCHMARK")

        # DISCOM Admin 1 isolation
        d1_client, _ = self._auth_client("discom1")
        d1_consumers = d1_client.get("/api/consumers/")
        d1_ids = [c["consumer_id"] for c in d1_consumers.data["results"]]
        self.assertIn("ORG1-101", d1_ids)
        self.assertNotIn("ORG2-201", d1_ids)

        roles_res = d1_client.get("/api/roles/")
        sa_role_id = [r["id"] for r in roles_res.data["results"] if r["code"] == RoleCodes.SUPER_ADMIN][0]
        bad_user = d1_client.post(
            "/api/users/",
            {"username": "rogue_admin", "email": "rogue@test.local", "password": "Password@123", "role": sa_role_id},
            format="json",
        )
        self.assertEqual(bad_user.status_code, 400)
        self.assertEqual(d1_client.get("/api/system-settings/").status_code, 403)

        b_client, _ = self._auth_client("billing1")
        self.assertEqual(b_client.post("/api/ml/train-bill-model/", {}, format="json").status_code, 403)

    def test_03_all_seven_role_dashboards_return_live_data(self):
        for uname, pwd in [
            ("superadmin", "SuperAdmin@PowerPulse2026"),
            ("discom1", "Password@123"),
            ("scientist1", "Password@123"),
            ("engineer1", "Password@123"),
            ("billing1", "Password@123"),
            ("inspector1", "Password@123"),
            ("consumer1", "Password@123"),
        ]:
            cl, _ = self._auth_client(uname, pwd)
            res = cl.get("/api/dashboard/summary/")
            self.assertEqual(res.status_code, 200, f"Dashboard failed for {uname}: {res.content}")
            self.assertIn("kpis", res.data)

    def test_04_dataset_validation_preprocessing_and_upload_api(self):
        raw_df = pd.DataFrame([
            {"Consumer ID": "ORG1-101", "Date": "2026-05-01", "Electricity Consumption (kWh)": 12.5, "Temperature": 32},
            {"Consumer ID": "ORG1-101", "Date": "2026-05-01", "Electricity Consumption (kWh)": 12.5, "Temperature": 32},
            {"Consumer ID": "ORG1-101", "Date": "02/05/2026", "Electricity Consumption (kWh)": None, "Temperature": 33},
            {"Consumer ID": "ORG1-101", "Date": "invalid-date", "Electricity Consumption (kWh)": 10.0, "Temperature": 30},
            {"Consumer ID": "ORG1-101", "Date": "2026-05-03", "Electricity Consumption (kWh)": -5.0, "Temperature": 31},
        ])
        val = validate_dataset(raw_df)
        self.assertTrue(val["is_valid"])
        self.assertEqual(val["duplicate_rows"], 1)
        self.assertEqual(val["invalid_date_rows"], 1)
        self.assertEqual(val["invalid_consumption_rows"], 2)

        clean_df, stats, _ = preprocess_consumption_dataframe(raw_df)
        self.assertEqual(stats["duplicate_rows_removed"], 1)
        self.assertEqual(stats["invalid_date_rows_dropped"], 1)
        self.assertEqual(stats["imputed_rows"], 2)
        self.assertEqual(len(clean_df), 3)

        ds_client, _ = self._auth_client("scientist1")
        csv_bytes = (
            "Consumer ID,Meter ID,Date,Electricity Consumption (kWh),Consumer Category\n"
            "ORG1-999,MTR-999,2026-05-01,11.2,RESIDENTIAL\n"
            "ORG1-999,MTR-999,2026-05-02,13.4,RESIDENTIAL\n"
        ).encode("utf-8")
        up_file = SimpleUploadedFile("sample_upload.csv", csv_bytes, content_type="text/csv")
        up_res = ds_client.post(
            "/api/datasets/",
            {"file": up_file, "organization": self.org1.id, "is_synthetic_demo": "true"},
            format="multipart",
        )
        self.assertEqual(up_res.status_code, 201)
        ds_id = up_res.data["dataset"]["id"]

        proc_res = ds_client.post(f"/api/datasets/{ds_id}/process/", {}, format="json")
        self.assertEqual(proc_res.status_code, 200)
        self.assertEqual(proc_res.data["status"], "COMPLETED")
        self.assertEqual(proc_res.data["valid_rows"], 2)

    def test_05_ml_pipelines_prediction_forecasting_anomaly_clustering(self):
        ds_client, _ = self._auth_client("scientist1")

        eda_res = ds_client.get("/api/ml/eda/")
        self.assertEqual(eda_res.status_code, 200)
        self.assertGreaterEqual(eda_res.data["summary_stats"]["record_count"], 400)

        train_res = ds_client.post("/api/ml/train-bill-model/", {"algorithm": "RANDOM_FOREST"}, format="json")
        self.assertEqual(train_res.status_code, 201)
        self.assertGreater(len(train_res.data["feature_importance"]), 0)

        pred_res = ds_client.post(
            "/api/ml/predict-bill/",
            {"consumer_id": self.c1.id, "billing_month": 5, "billing_year": 2026},
            format="json",
        )
        self.assertEqual(pred_res.status_code, 200)
        self.assertEqual(pred_res.data["bill_type"], "ESTIMATED_PREDICTION")
        self.assertGreater(pred_res.data["predicted_consumption_kwh"], 0)

        fc_res = ds_client.post(
            "/api/ml/forecast-demand/", {"algorithm": "GRADIENT_BOOSTING", "horizon_days": 7}, format="json"
        )
        self.assertEqual(fc_res.status_code, 201)
        self.assertEqual(len(fc_res.data["forecast_series"]), 7)
        self.assertIn("MAE", fc_res.data["metrics"])

        an_res = ds_client.post(
            "/api/ml/detect-anomalies/", {"method": "ISOLATION_FOREST", "contamination": 0.05}, format="json"
        )
        self.assertEqual(an_res.status_code, 200)
        self.assertGreaterEqual(an_res.data["anomalies_detected"], 1)

        cl_res = ds_client.post("/api/ml/cluster-households/", {"n_clusters": 3}, format="json")
        self.assertEqual(cl_res.status_code, 201)
        self.assertEqual(cl_res.data["n_clusters"], 3)
        self.assertEqual(len(cl_res.data["assignments"]), 4)

        tiny_df = pd.DataFrame([{"consumer_id": "X", "reading_date": "2026-01-01", "consumption_kwh": 5.0, "consumer_category": "RESIDENTIAL"}])
        with self.assertRaises(InsufficientDataError):
            train_bill_prediction_model(tiny_df)
        with self.assertRaises(InsufficientDataError):
            run_demand_forecast(tiny_df)
        with self.assertRaises(InsufficientDataError):
            run_household_clustering(tiny_df)

    def test_06_billing_inspector_workflow_and_exports(self):
        calc = calculate_slab_bill(320.0, category="RESIDENTIAL")
        self.assertEqual(calc["total_units_kwh"], 320.0)
        self.assertGreater(calc["energy_charges"], 0)

        b_client, _ = self._auth_client("billing1")
        bill_res = b_client.post(
            "/api/bills/generate_monthly_bill/",
            {"consumer_id": self.c1.id, "billing_month": 3, "billing_year": 2026},
            format="json",
        )
        self.assertEqual(bill_res.status_code, 201)
        self.assertEqual(bill_res.data["bill_type"], "OFFICIAL_UTILITY_BILL")

        for fmt in ("csv", "xlsx", "pdf"):
            rep = b_client.get(f"/api/reports/export/?report_type=monthly_consumption&file_format={fmt}")
            self.assertEqual(rep.status_code, 200)
            self.assertGreater(len(rep.content), 50)

        # Field Inspector submits meter reading & escalates inspection
        ins_client, _ = self._auth_client("inspector1")
        mr = ins_client.post(
            "/api/meter-readings/",
            {
                "consumer": self.c1.id,
                "meter": self.m1.id,
                "reading_date": "2026-05-10",
                "previous_reading_kwh": 1000.0,
                "current_reading_kwh": 1025.0,
                "remarks": "Physical check OK",
            },
            format="json",
        )
        self.assertEqual(mr.status_code, 201)
        self.assertEqual(mr.data["units_consumed"], 25.0)

    def test_07_rbac_summary_tariff_validator_and_quality_score(self):
        from accounts.rbac import get_role_permission_summary
        from consumers.services import DEFAULT_SLABS_BY_CATEGORY, validate_tariff_slabs
        summary = get_role_permission_summary(RoleCodes.DISCOM_ADMIN)
        self.assertGreater(summary["total_permissions"], 10)
        self.assertTrue(validate_tariff_slabs(DEFAULT_SLABS_BY_CATEGORY["RESIDENTIAL"]))
        bad_df = pd.DataFrame([{"Consumer ID": "A", "Date": "2026-01-01", "Electricity Consumption (kWh)": 10.0}])
        val = validate_dataset(bad_df)
        self.assertEqual(val["quality_score"], 100.0)

def test_08_ds_eda_and_hourly_profile_diagnostics(self):
        from datascience.eda import compute_hourly_profile
        from datascience.ingestion import get_file_metadata
        from datascience.preprocessing import clamp_outlier_kwh

        meta = get_file_metadata("sample.csv")
        self.assertTrue(meta["is_supported"])
        clamped = clamp_outlier_kwh(pd.Series([10.0, 12.0, 15.0, 10000.0]), upper_quantile=0.75)
        self.assertLess(clamped.max(), 10000.0)
        df = pd.DataFrame([
            {"reading_time": "09:00", "consumption_kwh": 4.2},
            {"reading_time": "19:00", "consumption_kwh": 7.5},
        ])
        profile = compute_hourly_profile(df)
        self.assertEqual(len(profile), 2)

def test_09_anomaly_risk_summary_and_cluster_distribution(self):
        from datascience.anomaly_detection import summarize_anomaly_risks
        from datascience.clustering import get_cluster_distribution

        risks = summarize_anomaly_risks([{"risk_level": "HIGH"}, {"risk_level": "HIGH"}, {"risk_level": "CRITICAL"}])
        self.assertEqual(risks["HIGH"], 2)
        self.assertEqual(risks["CRITICAL"], 1)
        dist = get_cluster_distribution([{"cluster_label": "Low"}, {"cluster_label": "Low"}, {"cluster_label": "High"}])
        self.assertEqual(dist["Low"], 2)

def test_10_recommendation_prioritizer_and_model_registry(self):
        from datascience.bill_prediction import get_supported_bill_algorithms
        from datascience.demand_forecasting import get_supported_forecast_models
        from datascience.recommendations import prioritize_recommendations

        ordered = prioritize_recommendations([
            {"priority": "LOW", "estimated_savings_kwh": 5.0},
            {"priority": "HIGH", "estimated_savings_kwh": 20.0},
            {"priority": "HIGH", "estimated_savings_kwh": 35.0},
        ])
        self.assertEqual(ordered[0]["estimated_savings_kwh"], 35.0)
        self.assertGreaterEqual(len(get_supported_bill_algorithms()), 3)
        self.assertIn("SARIMA", get_supported_forecast_models())
