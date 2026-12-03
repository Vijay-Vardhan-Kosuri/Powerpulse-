"""Serializers for Consumers, Meters, Consumption Records, Tariffs, and Billing."""
from rest_framework import serializers

from .models import (
    BillingRecord,
    Consumer,
    ConsumptionRecord,
    ElectricityMeter,
    MeterReading,
    TariffConfiguration,
)


class ElectricityMeterSerializer(serializers.ModelSerializer):
    consumer_code = serializers.CharField(source="consumer.consumer_id", read_only=True)

    class Meta:
        model = ElectricityMeter
        fields = [
            "id", "meter_id", "consumer", "consumer_code", "meter_type",
            "phase", "installation_date", "last_calibrated_at", "status", "created_at",
        ]


class ConsumerSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    organization_code = serializers.CharField(source="organization.code", read_only=True)
    division_name = serializers.CharField(source="division.name", read_only=True)
    service_area_name = serializers.CharField(source="service_area.name", read_only=True)
    meters = ElectricityMeterSerializer(many=True, read_only=True)

    class Meta:
        model = Consumer
        fields = [
            "id", "consumer_id", "user", "organization", "organization_name", "organization_code",
            "division", "division_name", "service_area", "service_area_name",
            "full_name", "category", "household_type", "sanctioned_load_kw", "household_size",
            "state", "district", "address", "is_synthetic_demo", "is_active", "meters",
            "created_at", "updated_at",
        ]


class TariffConfigurationSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True)

    class Meta:
        model = TariffConfiguration
        fields = [
            "id", "organization", "organization_name", "name", "consumer_category",
            "effective_from", "effective_to", "fixed_charge", "tax_percent",
            "subsidy_units_limit", "subsidy_rate_per_kwh", "additional_duty_per_kwh",
            "slabs", "is_active", "created_at",
        ]


class ConsumptionRecordSerializer(serializers.ModelSerializer):
    consumer_code = serializers.CharField(source="consumer.consumer_id", read_only=True)
    consumer_name = serializers.CharField(source="consumer.full_name", read_only=True)
    consumer_category = serializers.CharField(source="consumer.category", read_only=True)
    service_area_name = serializers.CharField(source="consumer.service_area.name", read_only=True)
    consumer_district = serializers.CharField(source="consumer.district", read_only=True)
    meter_code = serializers.CharField(source="meter.meter_id", read_only=True)

    class Meta:
        model = ConsumptionRecord
        fields = [
            "id", "consumer", "consumer_code", "consumer_name", "consumer_category",
            "service_area_name", "meter", "meter_code", "dataset_upload",
            "reading_date", "reading_time", "consumption_kwh", "tariff_rate", "estimated_cost",
            "temperature_c", "humidity_pct", "day_of_week", "is_weekend", "month", "year",
            "is_peak_hour", "is_synthetic_demo", "data_quality_flag", "created_at",
        ]


class MeterReadingSerializer(serializers.ModelSerializer):
    consumer_code = serializers.CharField(source="consumer.consumer_id", read_only=True)
    consumer_name = serializers.CharField(source="consumer.full_name", read_only=True)
    meter_code = serializers.CharField(source="meter.meter_id", read_only=True)
    recorded_by_name = serializers.CharField(source="recorded_by.username", read_only=True)

    class Meta:
        model = MeterReading
        fields = [
            "id", "meter", "meter_code", "consumer", "consumer_code", "consumer_name",
            "recorded_by", "recorded_by_name", "reading_date", "previous_reading_kwh",
            "current_reading_kwh", "units_consumed", "reading_source", "remarks", "created_at",
        ]
        read_only_fields = ["recorded_by", "units_consumed", "created_at"]

    def validate(self, attrs):
        prev_r = attrs.get("previous_reading_kwh", 0.0)
        curr_r = attrs.get("current_reading_kwh", 0.0)
        if curr_r < prev_r:
            raise serializers.ValidationError(
                {"current_reading_kwh": "Current meter reading cannot be less than previous reading."}
            )
        return attrs


class BillingRecordSerializer(serializers.ModelSerializer):
    consumer_code = serializers.CharField(source="consumer.consumer_id", read_only=True)
    consumer_name = serializers.CharField(source="consumer.full_name", read_only=True)
    consumer_category = serializers.CharField(source="consumer.category", read_only=True)
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    tariff_name = serializers.CharField(source="tariff_config.name", read_only=True)

    class Meta:
        model = BillingRecord
        fields = [
            "id", "bill_number", "consumer", "consumer_code", "consumer_name",
            "consumer_category", "organization", "organization_name", "tariff_config", "tariff_name",
            "billing_month", "billing_year", "total_units_kwh", "energy_charges",
            "fixed_charges", "additional_charges", "subsidy_amount", "tax_amount",
            "total_amount", "previous_bill_amount", "slab_breakdown", "bill_type", "status",
            "is_anomalous_variation", "variation_notes", "is_synthetic_demo", "created_at",
        ]
