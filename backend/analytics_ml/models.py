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
        indexes = [
            models.Index(fields=["organization", "horizon_type", "forecast_date"], name="idx_fc_org_hz_dt"),
        ]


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
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-detection_date", "-anomaly_score"]
        indexes = [
            models.Index(fields=["risk_level", "investigation_status", "-detection_date"], name="idx_anom_risk_st_dt"),
        ]


class HouseholdClusterResult(models.Model):
    consumer = models.ForeignKey(Consumer, on_delete=models.CASCADE, related_name="cluster_results")
    model_version = models.ForeignKey(ModelVersion, on_delete=models.CASCADE, related_name="cluster_results")
    cluster_id = models.IntegerField()
    cluster_label = models.CharField(max_length=120)
    avg_daily_kwh = models.FloatField()
    peak_ratio = models.FloatField(default=0.0)
    variance_score = models.FloatField(default=0.0)
    seasonal_index = models.FloatField(default=0.0)
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["cluster_id", "-avg_daily_kwh"]


class InspectionReport(models.Model):
    class MeterCondition(models.TextChoices):
        NORMAL = "NORMAL", "Normal"
        TAMPERED_SUSPECTED = "TAMPERED_SUSPECTED", "Suspected Irregularity / Verification Needed"
        DISPLAY_FAULT = "DISPLAY_FAULT", "Display Fault"
        SEAL_BROKEN = "SEAL_BROKEN", "Seal Damaged"
        BURNT_OR_DAMAGED = "BURNT_OR_DAMAGED", "Burnt or Damaged"

    class StatusChoices(models.TextChoices):
        ASSIGNED = "ASSIGNED", "Assigned"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        ESCALATED = "ESCALATED", "Escalated"

    anomaly_record = models.ForeignKey(
        AnomalyRecord, on_delete=models.SET_NULL, null=True, blank=True, related_name="inspections"
    )
    consumer = models.ForeignKey(Consumer, on_delete=models.CASCADE, related_name="inspections")
    meter = models.ForeignKey(ElectricityMeter, on_delete=models.CASCADE, related_name="inspections")
    inspector = models.ForeignKey(User, on_delete=models.CASCADE, related_name="assigned_inspections")
    assigned_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="created_inspections"
    )
    scheduled_date = models.DateField(null=True, blank=True)
    inspection_date = models.DateField(null=True, blank=True)
    meter_condition = models.CharField(max_length=30, choices=MeterCondition.choices, default=MeterCondition.NORMAL)
    observed_reading_kwh = models.FloatField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=StatusChoices.choices, default=StatusChoices.ASSIGNED)
    findings = models.TextField(blank=True)
    remarks = models.TextField(blank=True)
    escalated_to_discom = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class EnergyRecommendation(models.Model):
    class PriorityChoices(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"

    consumer = models.ForeignKey(Consumer, on_delete=models.CASCADE, related_name="recommendations")
    title = models.CharField(max_length=200)
    recommendation_text = models.TextField()
    reason = models.TextField()
    category = models.CharField(max_length=40, default="USAGE_COMPARISON")
    priority = models.CharField(max_length=20, choices=PriorityChoices.choices, default=PriorityChoices.MEDIUM)
    estimated_savings_kwh = models.FloatField(default=0.0)
    estimated_savings_pct = models.FloatField(default=0.0)
    estimated_savings_note = models.CharField(
        max_length=255,
        default="Estimated potential savings based on historical usage patterns; savings are not guaranteed.",
    )
    relevant_period = models.CharField(max_length=60, blank=True)
    is_acknowledged = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Notification(models.Model):
    class NotificationType(models.TextChoices):
        ANOMALY_ALERT = "ANOMALY_ALERT", "Abnormal Consumption Alert"
        HIGH_USAGE = "HIGH_USAGE", "High Electricity Usage"
        BILL_INCREASE = "BILL_INCREASE", "Predicted Bill Increase"
        PEAK_DEMAND = "PEAK_DEMAND", "Peak Demand Warning"
        DATASET_STATUS = "DATASET_STATUS", "Dataset Processing"
        MODEL_TRAINING = "MODEL_TRAINING", "Model Training"
        INSPECTION_UPDATE = "INSPECTION_UPDATE", "Inspection Update"
        SYSTEM = "SYSTEM", "System Notice"

    class Severity(models.TextChoices):
        INFO = "INFO", "Info"
        WARNING = "WARNING", "Warning"
        CRITICAL = "CRITICAL", "Critical"

    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, null=True, blank=True, related_name="notifications"
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(max_length=30, choices=NotificationType.choices, default=NotificationType.SYSTEM)
    severity = models.CharField(max_length=20, choices=Severity.choices, default=Severity.INFO)
    is_read = models.BooleanField(default=False, db_index=True)
    related_resource_type = models.CharField(max_length=60, blank=True)
    related_resource_id = models.CharField(max_length=60, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "-created_at"], name="idx_notif_rec_rd_dt"),
        ]


class SystemConfiguration(models.Model):
    key = models.CharField(max_length=100, unique=True, db_index=True)
    value = models.JSONField(default=dict)
    description = models.TextField(blank=True)
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["key"]
