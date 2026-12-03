"""ML Models, Versions, Evaluations, Forecasts, Anomalies, Clustering, Inspections, Recommendations, Notifications, Settings."""
from django.db import models

from accounts.models import Organization, ServiceArea, User
from consumers.models import Consumer, ConsumptionRecord, ElectricityMeter
from datasets.models import DatasetUpload


class MLModel(models.Model):
    class TaskType(models.TextChoices):
        BILL_PREDICTION = "BILL_PREDICTION", "Monthly Consumption & Bill Prediction"
        DEMAND_FORECASTING = "DEMAND_FORECASTING", "Power Demand Forecasting"
        ANOMALY_DETECTION = "ANOMALY_DETECTION", "Abnormal Consumption Detection"
        HOUSEHOLD_CLUSTERING = "HOUSEHOLD_CLUSTERING", "Household Consumption Clustering"

    name = models.CharField(max_length=150)
    task_type = models.CharField(max_length=40, choices=TaskType.choices, db_index=True)
    algorithm = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="ml_models")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["task_type", "-created_at"]

    def __str__(self):
        return f"{self.name} ({self.algorithm})"


class ModelVersion(models.Model):
    class TrainingStatus(models.TextChoices):
        TRAINING = "TRAINING", "Training"
        READY = "READY", "Ready"
        FAILED = "FAILED", "Failed"

    ml_model = models.ForeignKey(MLModel, on_delete=models.CASCADE, related_name="versions")
    version_tag = models.CharField(max_length=40)
    dataset_upload = models.ForeignKey(DatasetUpload, on_delete=models.SET_NULL, null=True, blank=True, related_name="model_versions")
    artifact_path = models.CharField(max_length=500, blank=True)
    hyperparameters = models.JSONField(default=dict, blank=True)
    feature_columns = models.JSONField(default=list, blank=True)
    feature_importance = models.JSONField(default=list, blank=True)
    training_sample_count = models.IntegerField(default=0)
    training_status = models.CharField(max_length=20, choices=TrainingStatus.choices, default=TrainingStatus.READY)
    error_message = models.TextField(blank=True)
    trained_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="trained_versions")
    trained_at = models.DateTimeField(auto_now_add=True)
    is_production = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-trained_at"]


class ModelEvaluationResult(models.Model):
    model_version = models.ForeignKey(ModelVersion, on_delete=models.CASCADE, related_name="evaluations")
    metric_name = models.CharField(max_length=40)
    metric_value = models.FloatField()
    split_type = models.CharField(max_length=20, default="TEST")
    details = models.JSONField(default=dict, blank=True)
    evaluated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["metric_name"]


class ForecastResult(models.Model):
    class HorizonType(models.TextChoices):
        NEXT_DAY = "NEXT_DAY", "Next Day"
        NEXT_7_DAYS = "NEXT_7_DAYS", "Next 7 Days"
        MONTHLY = "MONTHLY", "Monthly"
        PEAK_DEMAND = "PEAK_DEMAND", "Peak Demand"

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, null=True, blank=True, related_name="forecasts")
    service_area = models.ForeignKey(ServiceArea, on_delete=models.SET_NULL, null=True, blank=True, related_name="forecasts")
    model_version = models.ForeignKey(ModelVersion, on_delete=models.CASCADE, related_name="forecasts")
    horizon_type = models.CharField(max_length=25, choices=HorizonType.choices, default=HorizonType.NEXT_7_DAYS)
    forecast_date = models.DateField(db_index=True)
    forecast_hour = models.IntegerField(null=True, blank=True)
    predicted_demand_kwh = models.FloatField()
    actual_demand_kwh = models.FloatField(null=True, blank=True)
    lower_bound_kwh = models.FloatField(null=True, blank=True)
    upper_bound_kwh = models.FloatField(null=True, blank=True)
    is_peak_period = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["forecast_date", "forecast_hour"]


class AnomalyRecord(models.Model):
    class RiskLevel(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"
        CRITICAL = "CRITICAL", "Critical"

    class InvestigationStatus(models.TextChoices):
        OPEN = "OPEN", "Open (Requires Verification)"
        UNDER_REVIEW = "UNDER_REVIEW", "Under Review"
        INSPECTION_SCHEDULED = "INSPECTION_SCHEDULED", "Inspection Scheduled"
        VERIFIED_NORMAL = "VERIFIED_NORMAL", "Verified Normal"
        METER_FAULT_CONFIRMED = "METER_FAULT_CONFIRMED", "Meter Fault Confirmed"
        ESCALATED = "ESCALATED", "Escalated to DISCOM"

    consumer = models.ForeignKey(Consumer, on_delete=models.CASCADE, related_name="anomalies")
    meter = models.ForeignKey(ElectricityMeter, on_delete=models.CASCADE, related_name="anomalies")
    consumption_record = models.ForeignKey(
        ConsumptionRecord, on_delete=models.SET_NULL, null=True, blank=True, related_name="anomalies"
    )
    model_version = models.ForeignKey(
        ModelVersion, on_delete=models.SET_NULL, null=True, blank=True, related_name="anomalies"
    )
    detection_date = models.DateField(db_index=True)
    recorded_kwh = models.FloatField()
    expected_kwh = models.FloatField()
    deviation_pct = models.FloatField()
    anomaly_score = models.FloatField()
    detection_method = models.CharField(max_length=40, default="ISOLATION_FOREST")
    risk_level = models.CharField(max_length=20, choices=RiskLevel.choices, default=RiskLevel.MEDIUM, db_index=True)
    anomaly_type = models.CharField(max_length=40, default="IRREGULAR_PATTERN")
    investigation_status = models.CharField(
        max_length=30, choices=InvestigationStatus.choices, default=InvestigationStatus.OPEN, db_index=True
    )
    notes = models.TextField(blank=True)
    is_synthetic_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
