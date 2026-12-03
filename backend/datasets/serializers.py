from rest_framework import serializers
from .models import DataProcessingLog, DatasetUpload


class DataProcessingLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = DataProcessingLog
        fields = ["id", "step", "level", "message", "details", "created_at"]


class DatasetUploadSerializer(serializers.ModelSerializer):
    uploaded_by_username = serializers.CharField(source="uploaded_by.username", read_only=True)
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    quality_rate_pct = serializers.SerializerMethodField()
    logs = DataProcessingLogSerializer(many=True, read_only=True)

    def get_quality_rate_pct(self, obj):
        if not obj.total_rows:
            return 0.0
        return round((obj.valid_rows / obj.total_rows) * 100.0, 2)

    class Meta:
        model = DatasetUpload
        fields = [
            "id", "organization", "organization_name", "uploaded_by", "uploaded_by_username",
            "file_name", "file_format", "column_mapping", "detected_columns",
            "total_rows", "valid_rows", "duplicate_rows", "missing_value_rows",
            "invalid_rows", "imputed_rows", "status", "summary_stats",
            "is_synthetic_demo", "created_at", "completed_at", "logs",
        ]
