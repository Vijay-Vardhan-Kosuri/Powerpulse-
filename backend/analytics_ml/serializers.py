from rest_framework import serializers

from .models import (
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


class ModelEvaluationResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = ModelEvaluationResult
        fields = ["id", "metric_name", "metric_value", "split_type", "details", "evaluated_at"]


class ModelVersionSerializer(serializers.ModelSerializer):
    model_name = serializers.CharField(source="ml_model.name", read_only=True)
    task_type = serializers.CharField(source="ml_model.task_type", read_only=True)
    algorithm = serializers.CharField(source="ml_model.algorithm", read_only=True)
    trained_by_username = serializers.CharField(source="trained_by.username", read_only=True)
    evaluations = ModelEvaluationResultSerializer(many=True, read_only=True)
    metric_summary = serializers.SerializerMethodField()

    def get_metric_summary(self, obj):
        return {e.metric_name: e.metric_value for e in obj.evaluations.all()}

    class Meta:
        model = ModelVersion
        fields = [
            "id", "ml_model", "model_name", "task_type", "algorithm", "version_tag",
            "dataset_upload", "hyperparameters", "feature_columns", "feature_importance",
            "training_sample_count", "training_status", "error_message", "trained_by",
            "trained_by_username", "trained_at", "is_production", "evaluations",
        ]


class MLModelSerializer(serializers.ModelSerializer):
    versions = ModelVersionSerializer(many=True, read_only=True)

    class Meta:
        model = MLModel
        fields = ["id", "name", "task_type", "algorithm", "description", "is_active", "created_at", "versions"]


class ForecastResultSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    service_area_name = serializers.CharField(source="service_area.name", read_only=True)
    algorithm = serializers.CharField(source="model_version.ml_model.algorithm", read_only=True)

    class Meta:
        model = ForecastResult
        fields = [
            "id", "organization", "organization_name", "service_area", "service_area_name",
            "model_version", "algorithm", "horizon_type", "forecast_date", "forecast_hour",
            "predicted_demand_kwh", "actual_demand_kwh", "lower_bound_kwh", "upper_bound_kwh",
            "is_peak_period", "created_at",
        ]


class AnomalyRecordSerializer(serializers.ModelSerializer):
    consumer_code = serializers.CharField(source="consumer.consumer_id", read_only=True)
    consumer_name = serializers.CharField(source="consumer.full_name", read_only=True)
    service_area_name = serializers.CharField(source="consumer.service_area.name", read_only=True)
    meter_code = serializers.CharField(source="meter.meter_id", read_only=True)

    class Meta:
        model = AnomalyRecord
        fields = [
            "id", "consumer", "consumer_code", "consumer_name", "service_area_name",
            "meter", "meter_code", "consumption_record", "model_version",
            "detection_date", "recorded_kwh", "expected_kwh", "deviation_pct",
            "anomaly_score", "detection_method", "risk_level", "anomaly_type",
            "investigation_status", "notes", "is_synthetic_demo", "created_at", "updated_at",
        ]


class HouseholdClusterResultSerializer(serializers.ModelSerializer):
    consumer_code = serializers.CharField(source="consumer.consumer_id", read_only=True)
    consumer_name = serializers.CharField(source="consumer.full_name", read_only=True)
    consumer_category = serializers.CharField(source="consumer.category", read_only=True)

    class Meta:
        model = HouseholdClusterResult
        fields = [
            "id", "consumer", "consumer_code", "consumer_name", "consumer_category",
            "model_version", "cluster_id", "cluster_label", "avg_daily_kwh",
            "peak_ratio", "variance_score", "seasonal_index", "assigned_at",
        ]


class InspectionReportSerializer(serializers.ModelSerializer):
    consumer_code = serializers.CharField(source="consumer.consumer_id", read_only=True)
    consumer_name = serializers.CharField(source="consumer.full_name", read_only=True)
    service_area_name = serializers.CharField(source="consumer.service_area.name", read_only=True)
    meter_code = serializers.CharField(source="meter.meter_id", read_only=True)
    inspector_username = serializers.CharField(source="inspector.username", read_only=True)

    class Meta:
        model = InspectionReport
        fields = [
            "id", "anomaly_record", "consumer", "consumer_code", "consumer_name", "service_area_name",
            "meter", "meter_code", "inspector", "inspector_username", "assigned_by",
            "scheduled_date", "inspection_date", "meter_condition", "observed_reading_kwh",
            "status", "findings", "remarks", "escalated_to_discom", "created_at", "updated_at",
        ]


class EnergyRecommendationSerializer(serializers.ModelSerializer):
    consumer_code = serializers.CharField(source="consumer.consumer_id", read_only=True)
    consumer_name = serializers.CharField(source="consumer.full_name", read_only=True)

    class Meta:
        model = EnergyRecommendation
        fields = [
            "id", "consumer", "consumer_code", "consumer_name", "title", "recommendation_text",
            "reason", "category", "priority", "estimated_savings_kwh", "estimated_savings_pct",
            "estimated_savings_note", "relevant_period", "is_acknowledged", "created_at",
        ]


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id", "recipient", "organization", "title", "message", "notification_type",
            "severity", "is_read", "related_resource_type", "related_resource_id", "created_at",
        ]


class SystemConfigurationSerializer(serializers.ModelSerializer):
    class Meta:
        model = SystemConfiguration
        fields = ["id", "key", "value", "description", "updated_by", "updated_at"]
