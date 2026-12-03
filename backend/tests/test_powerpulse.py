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
