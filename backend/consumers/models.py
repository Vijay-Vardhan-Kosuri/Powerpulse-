"""Consumer, Electricity Meter, Consumption Record, Tariff, and Billing models."""
from django.db import models

from accounts.models import OperationalDivision, Organization, ServiceArea, User


class Consumer(models.Model):
    class CategoryChoices(models.TextChoices):
        RESIDENTIAL = "RESIDENTIAL", "Residential"
        COMMERCIAL = "COMMERCIAL", "Commercial"
        INDUSTRIAL = "INDUSTRIAL", "Industrial"
        AGRICULTURAL = "AGRICULTURAL", "Agricultural"
        INSTITUTIONAL = "INSTITUTIONAL", "Institutional"

    consumer_id = models.CharField(max_length=50, unique=True, db_index=True)
    user = models.OneToOneField(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="consumer_profile"
    )
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="consumers")
    division = models.ForeignKey(
        OperationalDivision, on_delete=models.SET_NULL, null=True, blank=True, related_name="consumers"
    )
    service_area = models.ForeignKey(
        ServiceArea, on_delete=models.SET_NULL, null=True, blank=True, related_name="consumers"
    )
    full_name = models.CharField(max_length=150)
    category = models.CharField(max_length=30, choices=CategoryChoices.choices, default=CategoryChoices.RESIDENTIAL, db_index=True)
    household_type = models.CharField(max_length=60, default="2BHK")
    sanctioned_load_kw = models.FloatField(default=3.0)
    household_size = models.IntegerField(default=4)
    state = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=100, blank=True, db_index=True)
    address = models.TextField(blank=True)
    is_synthetic_demo = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["consumer_id"]
        indexes = [
            models.Index(fields=["organization", "category"]),
            models.Index(fields=["service_area", "is_active"]),
            models.Index(fields=["organization", "category", "is_active"], name="idx_cons_org_cat_act"),
        ]

    def __str__(self):
        return f"{self.consumer_id} - {self.full_name}"


class ElectricityMeter(models.Model):
    class MeterType(models.TextChoices):
        SMART = "SMART", "Smart Meter"
        DIGITAL = "DIGITAL", "Digital Meter"
        PREPAID = "PREPAID", "Prepaid Meter"

    class PhaseType(models.TextChoices):
        SINGLE = "SINGLE_PHASE", "Single Phase"
        THREE = "THREE_PHASE", "Three Phase"

    class StatusChoices(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        FAULTY = "FAULTY", "Faulty"
        DISCONNECTED = "DISCONNECTED", "Disconnected"
        REPLACED = "REPLACED", "Replaced"

    meter_id = models.CharField(max_length=60, unique=True, db_index=True)
    consumer = models.ForeignKey(Consumer, on_delete=models.CASCADE, related_name="meters")
    meter_type = models.CharField(max_length=20, choices=MeterType.choices, default=MeterType.SMART)
    phase = models.CharField(max_length=20, choices=PhaseType.choices, default=PhaseType.SINGLE)
    installation_date = models.DateField(null=True, blank=True)
    last_calibrated_at = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=StatusChoices.choices, default=StatusChoices.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["meter_id"]

    def __str__(self):
        return f"{self.meter_id} ({self.consumer.consumer_id})"


class TariffConfiguration(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, null=True, blank=True, related_name="tariffs"
    )
    name = models.CharField(max_length=150)
    consumer_category = models.CharField(max_length=30, default="RESIDENTIAL", db_index=True)
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    fixed_charge = models.FloatField(default=50.0)
    tax_percent = models.FloatField(default=5.0)
    subsidy_units_limit = models.FloatField(default=0.0)
    subsidy_rate_per_kwh = models.FloatField(default=0.0)
    additional_duty_per_kwh = models.FloatField(default=0.15)
    # List of {"min_kwh": 0, "max_kwh": 100, "rate_per_kwh": 3.5} (max_kwh=None for open-ended top slab)
    slabs = models.JSONField(default=list)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_from", "consumer_category"]

    def __str__(self):
        return f"{self.name} ({self.consumer_category})"


class ConsumptionRecord(models.Model):
    class QualityFlag(models.TextChoices):
        VALID = "VALID", "Valid"
        IMPUTED = "IMPUTED", "Imputed"
        CORRECTED = "CORRECTED", "Corrected"

    consumer = models.ForeignKey(Consumer, on_delete=models.CASCADE, related_name="consumption_records")
    meter = models.ForeignKey(ElectricityMeter, on_delete=models.CASCADE, related_name="consumption_records")
    dataset_upload = models.ForeignKey(
        "datasets.DatasetUpload", on_delete=models.SET_NULL, null=True, blank=True, related_name="records"
    )
    reading_date = models.DateField(db_index=True)
    reading_time = models.TimeField(null=True, blank=True)
    consumption_kwh = models.FloatField()
    tariff_rate = models.FloatField(default=5.5)
    estimated_cost = models.FloatField(default=0.0)
    temperature_c = models.FloatField(null=True, blank=True)
    humidity_pct = models.FloatField(null=True, blank=True)
    day_of_week = models.IntegerField(default=0)
    is_weekend = models.BooleanField(default=False)
    month = models.IntegerField(db_index=True)
    year = models.IntegerField(db_index=True)
    is_peak_hour = models.BooleanField(default=False)
    is_synthetic_demo = models.BooleanField(default=False, db_index=True)
    data_quality_flag = models.CharField(max_length=20, choices=QualityFlag.choices, default=QualityFlag.VALID)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-reading_date", "-reading_time"]
        indexes = [
            models.Index(fields=["consumer", "reading_date"]),
            models.Index(fields=["year", "month"]),
            models.Index(fields=["reading_date", "is_peak_hour"]),
        ]

    def __str__(self):
        return f"{self.consumer.consumer_id} | {self.reading_date} | {self.consumption_kwh} kWh"


class MeterReading(models.Model):
    class SourceChoices(models.TextChoices):
        MANUAL_INSPECTOR = "MANUAL_INSPECTOR", "Field Inspector"
        SMART_METER = "SMART_METER", "Smart Meter"
        CONSUMER_SELF = "CONSUMER_SELF", "Consumer Submission"
        DATASET_IMPORT = "DATASET_IMPORT", "Dataset Import"

    meter = models.ForeignKey(ElectricityMeter, on_delete=models.CASCADE, related_name="meter_readings")
    consumer = models.ForeignKey(Consumer, on_delete=models.CASCADE, related_name="meter_readings")
    recorded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="recorded_readings")
    reading_date = models.DateField(db_index=True)
    previous_reading_kwh = models.FloatField(default=0.0)
    current_reading_kwh = models.FloatField()
    units_consumed = models.FloatField()
    reading_source = models.CharField(max_length=30, choices=SourceChoices.choices, default=SourceChoices.MANUAL_INSPECTOR)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-reading_date", "-created_at"]
        indexes = [
            models.Index(fields=["consumer", "-reading_date"], name="idx_mr_cons_dt"),
        ]


class BillingRecord(models.Model):
    class BillType(models.TextChoices):
        OFFICIAL_UTILITY_BILL = "OFFICIAL_UTILITY_BILL", "Official Utility Bill"
        ESTIMATED_PREDICTION = "ESTIMATED_PREDICTION", "Estimated Bill Prediction"

    class BillStatus(models.TextChoices):
        GENERATED = "GENERATED", "Generated"
        PAID = "PAID", "Paid"
        OVERDUE = "OVERDUE", "Overdue"
        DISPUTED = "DISPUTED", "Disputed"
        ESTIMATE_ONLY = "ESTIMATE_ONLY", "Estimate Only (Non-Official)"

    bill_number = models.CharField(max_length=60, unique=True, db_index=True)
    consumer = models.ForeignKey(Consumer, on_delete=models.CASCADE, related_name="bills")
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="bills")
    tariff_config = models.ForeignKey(
        TariffConfiguration, on_delete=models.SET_NULL, null=True, blank=True, related_name="bills"
    )
    billing_month = models.IntegerField()
    billing_year = models.IntegerField()
    total_units_kwh = models.FloatField()
    energy_charges = models.FloatField()
    fixed_charges = models.FloatField(default=0.0)
    additional_charges = models.FloatField(default=0.0)
    subsidy_amount = models.FloatField(default=0.0)
    tax_amount = models.FloatField(default=0.0)
    total_amount = models.FloatField()
    previous_bill_amount = models.FloatField(null=True, blank=True)
    slab_breakdown = models.JSONField(default=list, blank=True)
    bill_type = models.CharField(max_length=30, choices=BillType.choices, default=BillType.OFFICIAL_UTILITY_BILL)
    status = models.CharField(max_length=25, choices=BillStatus.choices, default=BillStatus.GENERATED)
    is_anomalous_variation = models.BooleanField(default=False)
    variation_notes = models.CharField(max_length=255, blank=True)
    is_synthetic_demo = models.BooleanField(default=False)
    generated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="generated_bills")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-billing_year", "-billing_month", "-created_at"]
        indexes = [
            models.Index(fields=["consumer", "billing_year", "billing_month"]),
            models.Index(fields=["bill_type", "is_anomalous_variation"]),
            models.Index(fields=["organization", "billing_year", "billing_month", "status"], name="idx_bill_org_ym_st"),
        ]

    def __str__(self):
        return f"{self.bill_number} ({self.bill_type})"
