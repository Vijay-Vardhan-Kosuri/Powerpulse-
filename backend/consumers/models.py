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


