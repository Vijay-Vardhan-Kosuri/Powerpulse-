"""Dataset Upload and Data Processing Log models."""
from django.db import models
from accounts.models import Organization, User


class DatasetUpload(models.Model):
    class StatusChoices(models.TextChoices):
        UPLOADED = "UPLOADED", "Uploaded (Pending Mapping/Processing)"
        VALIDATED = "VALIDATED", "Validated"
        PROCESSING = "PROCESSING", "Processing"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, null=True, blank=True, related_name="datasets"
    )
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="uploaded_datasets")
    file_name = models.CharField(max_length=255)
    file_format = models.CharField(max_length=10)
    file_path = models.CharField(max_length=500)
    column_mapping = models.JSONField(default=dict, blank=True)
    detected_columns = models.JSONField(default=list, blank=True)
    total_rows = models.IntegerField(default=0)
    valid_rows = models.IntegerField(default=0)
    duplicate_rows = models.IntegerField(default=0)
    missing_value_rows = models.IntegerField(default=0)
    invalid_rows = models.IntegerField(default=0)
    imputed_rows = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=StatusChoices.choices, default=StatusChoices.UPLOADED)
    summary_stats = models.JSONField(default=dict, blank=True)
    is_synthetic_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "status", "-created_at"], name="idx_ds_org_st_dt"),
        ]

    def __str__(self):
        return f"{self.file_name} ({self.status})"


class DataProcessingLog(models.Model):
    class LevelChoices(models.TextChoices):
        INFO = "INFO", "Info"
        WARNING = "WARNING", "Warning"
        ERROR = "ERROR", "Error"

    dataset_upload = models.ForeignKey(DatasetUpload, on_delete=models.CASCADE, related_name="logs")
    step = models.CharField(max_length=50)
    level = models.CharField(max_length=20, choices=LevelChoices.choices, default=LevelChoices.INFO)
    message = models.TextField()
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
