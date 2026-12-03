"""Dataset Upload, Column Mapping, Validation, Preprocessing, DB Ingestion, and Export Views."""
import json
from pathlib import Path
import uuid

from django.conf import settings
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
import pandas as pd
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import OperationalDivision, Organization, RoleCodes, ServiceArea
from accounts.rbac import HasPermissionCode, log_audit_event
from consumers.models import Consumer, ConsumptionRecord, ElectricityMeter
from datascience.ingestion import ALLOWED_EXTENSIONS, inspect_dataframe, load_tabular_file
from datascience.preprocessing import preprocess_consumption_dataframe
from datascience.validation import CANONICAL_FIELDS, suggest_column_mapping, validate_dataset
from .models import DataProcessingLog, DatasetUpload
from .serializers import DatasetUploadSerializer


class DatasetUploadViewSet(viewsets.ModelViewSet):
    serializer_class = DatasetUploadSerializer
    permission_classes = [IsAuthenticated, HasPermissionCode]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    permission_map = {
        "list": "datasets.view",
        "retrieve": "datasets.view",
        "create": "datasets.upload",
        "destroy": "datasets.upload",
        "preview": "datasets.view",
        "validate_mapping": "datasets.upload",
        "process": "datasets.upload",
        "export": "datasets.export",
        "canonical_fields": "datasets.view",
    }

    def get_queryset(self):
        user = self.request.user
        qs = DatasetUpload.objects.select_related("organization", "uploaded_by").prefetch_related("logs")
        if user.role_code in (RoleCodes.SUPER_ADMIN, RoleCodes.DATA_SCIENTIST):
            return qs
        if user.organization_id:
            return qs.filter(organization_id=user.organization_id)
        return qs.none()

    def create(self, request, *args, **kwargs):
        uploaded_file = request.FILES.get("file")
        if not uploaded_file:
            return Response({"message": "No file provided under 'file'."}, status=status.HTTP_400_BAD_REQUEST)

        ext = Path(uploaded_file.name).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            return Response(
                {"message": f"Unsupported file extension '{ext}'. Only CSV and Excel (.xlsx, .xls) files are allowed."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        org_id = request.data.get("organization") or request.user.organization_id
        org = Organization.objects.filter(id=org_id).first() if org_id else Organization.objects.first()
        if not org:
            return Response({"message": "An active DISCOM organization is required."}, status=status.HTTP_400_BAD_REQUEST)

        is_demo = str(request.data.get("is_synthetic_demo", "false")).lower() in ("true", "1", "yes")
        safe_filename = f"{uuid.uuid4().hex[:10]}_{Path(uploaded_file.name).name}"
        dest_path = Path(settings.UPLOAD_DIR) / safe_filename
        with open(dest_path, "wb+") as dest:
            for chunk in uploaded_file.chunks():
                dest.write(chunk)

        try:
            df, fmt = load_tabular_file(dest_path)
            inspection = inspect_dataframe(df, preview_rows=20)
            suggested_map = suggest_column_mapping(inspection["columns"])
            raw_mapping = request.data.get("column_mapping")
            if raw_mapping:
                if isinstance(raw_mapping, str):
                    suggested_map = json.loads(raw_mapping)
                elif isinstance(raw_mapping, dict):
                    suggested_map = raw_mapping
            validation_report = validate_dataset(df, suggested_map)
        except Exception as exc:
            dataset = DatasetUpload.objects.create(
                organization=org,
                uploaded_by=request.user,
                file_name=uploaded_file.name,
                file_format=ext.replace(".", "").upper(),
                file_path=str(dest_path),
                status=DatasetUpload.StatusChoices.FAILED,
                is_synthetic_demo=is_demo,
            )
            DataProcessingLog.objects.create(
                dataset_upload=dataset,
                step="INGESTION",
                level="ERROR",
                message=f"Dataset ingestion failed: {exc}",
            )
            return Response({"message": f"Failed to parse uploaded file: {exc}"}, status=status.HTTP_400_BAD_REQUEST)

        missing_total = sum(validation_report["missing_values_by_field"].values())
        dataset = DatasetUpload.objects.create(
            organization=org,
            uploaded_by=request.user,
            file_name=uploaded_file.name,
            file_format=fmt,
            file_path=str(dest_path),
            column_mapping=validation_report["effective_mapping"],
            detected_columns=inspection["columns"],
            total_rows=inspection["total_rows"],
            duplicate_rows=validation_report["duplicate_rows"],
            missing_value_rows=missing_total,
            invalid_rows=validation_report["invalid_date_rows"] + validation_report["invalid_consumption_rows"],
            status=DatasetUpload.StatusChoices.VALIDATED if validation_report["is_valid"] else DatasetUpload.StatusChoices.UPLOADED,
            summary_stats={"inspection": inspection, "validation": validation_report},
            is_synthetic_demo=is_demo,
        )
        DataProcessingLog.objects.create(
            dataset_upload=dataset,
            step="INGESTION",
            level="INFO" if validation_report["is_valid"] else "WARNING",
            message=f"Ingested {inspection['total_rows']} rows with {len(inspection['columns'])} columns.",
            details=validation_report,
        )
        log_audit_event(
            request,
            action="UPLOAD_DATASET",
            resource_type="DatasetUpload",
            resource_id=str(dataset.id),
            details={"file_name": dataset.file_name, "rows": dataset.total_rows},
        )
        return Response(
            {
                "dataset": DatasetUploadSerializer(dataset).data,
                "preview": inspection["preview"],
                "validation": validation_report,
                "canonical_fields": CANONICAL_FIELDS,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["get"])
    def canonical_fields(self, request):
        return Response({"canonical_fields": CANONICAL_FIELDS})

    @action(detail=True, methods=["get"])
    def preview(self, request, pk=None):
        dataset = self.get_object()
        df, _ = load_tabular_file(dataset.file_path)
        inspection = inspect_dataframe(df, preview_rows=25)
        validation_report = validate_dataset(df, dataset.column_mapping)
        return Response({
            "dataset": DatasetUploadSerializer(dataset).data,
            "preview": inspection["preview"],
            "validation": validation_report,
            "canonical_fields": CANONICAL_FIELDS,
        })

    @action(detail=True, methods=["post"])
    def validate_mapping(self, request, pk=None):
        dataset = self.get_object()
        mapping = request.data.get("column_mapping") or dataset.column_mapping
        df, _ = load_tabular_file(dataset.file_path)
        validation_report = validate_dataset(df, mapping)
        dataset.column_mapping = validation_report["effective_mapping"]
        dataset.duplicate_rows = validation_report["duplicate_rows"]
        dataset.missing_value_rows = sum(validation_report["missing_values_by_field"].values())
        dataset.invalid_rows = validation_report["invalid_date_rows"] + validation_report["invalid_consumption_rows"]
        dataset.status = (
            DatasetUpload.StatusChoices.VALIDATED
            if validation_report["is_valid"]
            else DatasetUpload.StatusChoices.UPLOADED
        )
        dataset.save()
        return Response({"validation": validation_report, "dataset": DatasetUploadSerializer(dataset).data})

    @action(detail=True, methods=["post"])
    def process(self, request, pk=None):
        """Preprocess dataset with configured column mapping and persist records to database."""
        dataset = self.get_object()
        mapping = request.data.get("column_mapping") or dataset.column_mapping
        impute_missing = str(request.data.get("impute_missing", "true")).lower() in ("true", "1", "yes")

        dataset.status = DatasetUpload.StatusChoices.PROCESSING
        dataset.save(update_fields=["status"])

        try:
            raw_df, _ = load_tabular_file(dataset.file_path)
            clean_df, stats, proc_logs = preprocess_consumption_dataframe(
                raw_df, column_mapping=mapping, impute_missing_kwh=impute_missing
            )
            org = dataset.organization or Organization.objects.first()
            default_div = org.divisions.first()
            default_area = org.service_areas.first()

            with transaction.atomic():
                # Cache existing consumers, meters, divisions, service areas for fast bulk loading
                existing_consumers = {
                    c.consumer_id: c for c in Consumer.objects.filter(organization=org)
                }
                existing_meters = {
                    m.meter_id: m for m in ElectricityMeter.objects.filter(consumer__organization=org)
                }
                area_lookup = {a.name.lower(): a for a in ServiceArea.objects.filter(organization=org)}

                records_to_create = []
                for _, row in clean_df.iterrows():
                    cid = str(row["consumer_id"])
                    mid = str(row["meter_id"])
                    cat = str(row["consumer_category"]).upper()
                    if cat not in dict(Consumer.CategoryChoices.choices):
                        cat = Consumer.CategoryChoices.RESIDENTIAL

                    consumer = existing_consumers.get(cid)
                    if not consumer:
                        area_name = str(row.get("service_area", "")).strip()
                        area_obj = area_lookup.get(area_name.lower()) if area_name else default_area
                        if area_name and not area_obj and default_div:
                            area_obj = ServiceArea.objects.create(
                                organization=org,
                                division=default_div,
                                code=f"AREA-{uuid.uuid4().hex[:6].upper()}",
                                name=area_name[:150],
                            )
                            area_lookup[area_name.lower()] = area_obj

                        consumer = Consumer.objects.create(
                            consumer_id=cid,
                            organization=org,
                            division=default_div,
                            service_area=area_obj or default_area,
                            full_name=f"Consumer {cid}",
                            category=cat,
                            household_type=str(row.get("household_type") or "2BHK")[:60],
                            state=str(row.get("state") or org.state)[:100],
                            district=str(row.get("district") or (default_div.district if default_div else ""))[:100],
                            is_synthetic_demo=dataset.is_synthetic_demo,
                        )
                        existing_consumers[cid] = consumer

                    meter = existing_meters.get(mid)
                    if not meter:
                        meter = ElectricityMeter.objects.filter(meter_id=mid).first()
                        if not meter:
                            meter = ElectricityMeter.objects.create(
                                meter_id=mid,
                                consumer=consumer,
                                meter_type="SMART",
                                status="ACTIVE",
                            )
                        existing_meters[mid] = meter

                    records_to_create.append(
                        ConsumptionRecord(
                            consumer=consumer,
                            meter=meter,
                            dataset_upload=dataset,
                            reading_date=row["reading_date"],
                            reading_time=row["reading_time"] if pd.notnull(row["reading_time"]) else None,
                            consumption_kwh=float(row["consumption_kwh"]),
                            tariff_rate=float(row["tariff_rate"]),
                            estimated_cost=float(row["estimated_cost"]),
                            temperature_c=float(row["temperature_c"]) if pd.notnull(row["temperature_c"]) else None,
                            humidity_pct=float(row["humidity_pct"]) if pd.notnull(row["humidity_pct"]) else None,
                            day_of_week=int(row["day_of_week"]),
                            is_weekend=bool(row["is_weekend"]),
                            month=int(row["month"]),
                            year=int(row["year"]),
                            is_peak_hour=bool(row["is_peak_hour"]),
                            is_synthetic_demo=dataset.is_synthetic_demo,
                            data_quality_flag=str(row["data_quality_flag"]),
                        )
                    )

                ConsumptionRecord.objects.bulk_create(records_to_create, batch_size=500)

                for log_entry in proc_logs:
                    DataProcessingLog.objects.create(
                        dataset_upload=dataset,
                        step=log_entry["step"],
                        level=log_entry["level"],
                        message=log_entry["message"],
                        details=log_entry.get("details", {}),
                    )

                dataset.column_mapping = mapping
                dataset.valid_rows = stats["valid_rows"]
                dataset.duplicate_rows = stats["duplicate_rows_removed"]
                dataset.missing_value_rows = stats["missing_kwh_detected"]
                dataset.invalid_rows = stats["invalid_date_rows_dropped"] + stats["invalid_meter_readings"]
                dataset.imputed_rows = stats["imputed_rows"]
                dataset.summary_stats = stats
                dataset.status = DatasetUpload.StatusChoices.COMPLETED
                dataset.completed_at = timezone.now()
                dataset.save()

            log_audit_event(
                request,
                action="PROCESS_DATASET",
                resource_type="DatasetUpload",
                resource_id=str(dataset.id),
                details=stats,
            )
            return Response(DatasetUploadSerializer(dataset).data)

        except Exception as exc:
            dataset.status = DatasetUpload.StatusChoices.FAILED
            dataset.save(update_fields=["status"])
            DataProcessingLog.objects.create(
                dataset_upload=dataset,
                step="DB_LOAD",
                level="ERROR",
                message=f"Dataset processing failed: {exc}",
            )
            # Emit notification on dataset failure
            from analytics_ml.models import Notification
            Notification.objects.create(
                recipient=request.user,
                organization=dataset.organization,
                title=f"Dataset Processing Failed: {dataset.file_name}",
                message=str(exc),
                notification_type=Notification.NotificationType.DATASET_STATUS,
                severity=Notification.Severity.CRITICAL,
                related_resource_type="DatasetUpload",
                related_resource_id=str(dataset.id),
            )
            return Response({"message": f"Processing failed: {exc}"}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["get"])
    def export(self, request, pk=None):
        dataset = self.get_object()
        file_format = request.query_params.get("file_format", "csv").lower()
        if file_format not in ("csv", "xlsx"):
            return Response({"message": "Unsupported export format. Choose csv or xlsx."}, status=status.HTTP_400_BAD_REQUEST)
        qs = ConsumptionRecord.objects.filter(dataset_upload=dataset).select_related("consumer", "meter")
        rows = [
            {
                "consumer_id": r.consumer.consumer_id,
                "meter_id": r.meter.meter_id,
                "reading_date": str(r.reading_date),
                "reading_time": str(r.reading_time or ""),
                "consumer_category": r.consumer.category,
                "consumption_kwh": r.consumption_kwh,
                "tariff_rate": r.tariff_rate,
                "estimated_cost": r.estimated_cost,
                "temperature_c": r.temperature_c,
                "humidity_pct": r.humidity_pct,
                "data_quality_flag": r.data_quality_flag,
            }
            for r in qs
        ]
        df = pd.DataFrame(rows)
        if file_format == "xlsx":
            resp = HttpResponse(
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
            resp["Content-Disposition"] = f'attachment; filename="processed_dataset_{dataset.id}.xlsx"'
            df.to_excel(resp, index=False, engine="openpyxl")
            return resp

        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = f'attachment; filename="processed_dataset_{dataset.id}.csv"'
        df.to_csv(resp, index=False)
        return resp
