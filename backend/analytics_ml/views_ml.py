"""ML Pipeline Views: EDA, Model Training, Bill Prediction, Demand Forecasting, Anomaly Detection, Clustering & Inspections."""
from datetime import date, datetime
import uuid

from django.db import transaction
from django.db.models import Sum
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Organization, RoleCodes, User
from accounts.rbac import HasPermissionCode, log_audit_event, require_permissions, scope_consumers_queryset
from consumers.models import BillingRecord, Consumer, ConsumptionRecord
from consumers.services import calculate_slab_bill, get_active_tariff
from datascience.anomaly_detection import detect_consumption_anomalies
from datascience.bill_prediction import predict_monthly_consumption, train_bill_prediction_model
from datascience.clustering import run_household_clustering
from datascience.demand_forecasting import run_demand_forecast
from datascience.eda import compute_eda_summary
from datascience.feature_engineering import InsufficientDataError, build_monthly_bill_features

from .models import (
    AnomalyRecord,
    ForecastResult,
    HouseholdClusterResult,
    InspectionReport,
    MLModel,
    ModelEvaluationResult,
    ModelVersion,
    Notification,
)
from .serializers import (
    AnomalyRecordSerializer,
    ForecastResultSerializer,
    HouseholdClusterResultSerializer,
    InspectionReportSerializer,
    MLModelSerializer,
    ModelVersionSerializer,
)
from .services import get_scoped_consumption_dataframe


class EDAView(APIView):
    """Run Exploratory Data Analysis on scoped database consumption records."""
    permission_classes = [IsAuthenticated, require_permissions("ml.eda", "analytics.view")]

    def get(self, request):
        df = get_scoped_consumption_dataframe(
            request.user,
            organization_id=request.query_params.get("organization"),
            start_date=request.query_params.get("start_date"),
            end_date=request.query_params.get("end_date"),
            category=request.query_params.get("category"),
        )
        return Response(compute_eda_summary(df))


class MLModelViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = MLModel.objects.prefetch_related("versions__evaluations").all()
    serializer_class = MLModelSerializer
    permission_classes = [IsAuthenticated, require_permissions("ml.evaluate", "ml.train")]
    filterset_fields = ["task_type", "algorithm", "is_active"]

    @action(detail=False, methods=["get"])
    def supported_algorithms(self, request):
        from datascience.bill_prediction import get_supported_bill_algorithms
        from datascience.demand_forecasting import get_supported_forecast_models
        from datascience.anomaly_detection import ANOMALY_METHODS
        return Response({
            "bill_prediction": get_supported_bill_algorithms(),
            "demand_forecasting": get_supported_forecast_models(),
            "anomaly_detection": list(ANOMALY_METHODS),
        })

    @action(detail=False, methods=["get"])
    def versions(self, request):
        qs = ModelVersion.objects.select_related("ml_model", "trained_by").prefetch_related("evaluations")
        task_type = request.query_params.get("task_type")
        if task_type:
            qs = qs.filter(ml_model__task_type=task_type)
        return Response(ModelVersionSerializer(qs, many=True).data)

    @action(detail=False, methods=["post"], permission_classes=[IsAuthenticated, require_permissions("ml.train")])
    def activate_version(self, request):
        version_id = request.data.get("version_id")
        mv = ModelVersion.objects.select_related("ml_model").filter(id=version_id).first()
        if not mv:
            return Response({"message": "Model version not found."}, status=status.HTTP_404_NOT_FOUND)
        ModelVersion.objects.filter(ml_model__task_type=mv.ml_model.task_type).update(is_production=False)
        mv.is_production = True
        mv.save(update_fields=["is_production"])
        log_audit_event(request, action="ACTIVATE_MODEL_VERSION", resource_type="ModelVersion", resource_id=str(mv.id))
        return Response(ModelVersionSerializer(mv).data)


class TrainBillModelView(APIView):
    """Train Regression Model (Linear Regression / Random Forest / XGBoost) for Monthly Bill Prediction."""
    permission_classes = [IsAuthenticated, require_permissions("ml.train")]

    def post(self, request):
        algorithm = request.data.get("algorithm", "RANDOM_FOREST").upper()
        org_id = request.data.get("organization")
        df = get_scoped_consumption_dataframe(request.user, organization_id=org_id)

        version_tag = f"v{datetime.now().strftime('%Y%m%d%H%M%S')}"
        try:
            result = train_bill_prediction_model(df, algorithm=algorithm, version_tag=version_tag)
        except InsufficientDataError as exc:
            return Response({"insufficient_data": True, "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            ml_model, _ = MLModel.objects.get_or_create(
                task_type=MLModel.TaskType.BILL_PREDICTION,
                algorithm=result["algorithm"],
                defaults={
                    "name": f"Bill Prediction - {result['algorithm'].replace('_', ' ').title()}",
                    "description": "Regression model predicting monthly electricity consumption (kWh) for slab-based bill estimation.",
                    "created_by": request.user,
                },
            )
            ModelVersion.objects.filter(ml_model__task_type=MLModel.TaskType.BILL_PREDICTION).update(is_production=False)
            mv = ModelVersion.objects.create(
                ml_model=ml_model,
                version_tag=version_tag,
                artifact_path=result["artifact_path"],
                hyperparameters=result["hyperparameters"],
                feature_columns=result["feature_columns"],
                feature_importance=result["feature_importance"],
                training_sample_count=result["training_sample_count"],
                training_status=ModelVersion.TrainingStatus.READY,
                trained_by=request.user,
                is_production=True,
            )
            for m_name, m_val in result["metrics"].items():
                ModelEvaluationResult.objects.create(
                    model_version=mv,
                    metric_name=m_name,
                    metric_value=float(m_val),
                    split_type="TEST",
                )
            Notification.objects.create(
                recipient=request.user,
                title=f"ML Model Trained: {ml_model.name}",
                message=f"Version {version_tag} ready on {result['training_sample_count']} samples (R2={result['metrics'].get('R2')}, RMSE={result['metrics'].get('RMSE')}).",
                notification_type=Notification.NotificationType.MODEL_TRAINING,
                severity=Notification.Severity.INFO,
                related_resource_type="ModelVersion",
                related_resource_id=str(mv.id),
            )

        log_audit_event(
            request,
            action="TRAIN_BILL_MODEL",
            resource_type="ModelVersion",
            resource_id=str(mv.id),
            details={"algorithm": result["algorithm"], "metrics": result["metrics"]},
        )
        return Response(ModelVersionSerializer(mv).data, status=status.HTTP_201_CREATED)


class PredictBillView(APIView):
    """Predict monthly electricity consumption and estimate slab-based bill using persisted ML model."""
    permission_classes = [IsAuthenticated, require_permissions("billing.predict")]

    def post(self, request):
        allowed_consumers = scope_consumers_queryset(request.user, Consumer.objects.all())
        cid = request.data.get("consumer_id")
        if cid:
            consumer = allowed_consumers.filter(id=cid).first() or allowed_consumers.filter(consumer_id=cid).first()
        else:
            consumer = allowed_consumers.first()
        if not consumer:
            return Response({"message": "Consumer not found in your authorized scope."}, status=status.HTTP_404_NOT_FOUND)

        target_month = int(request.data.get("billing_month", date.today().month))
        target_year = int(request.data.get("billing_year", date.today().year))
        current_kwh_so_far = request.data.get("current_consumption_kwh")
        avg_temp = float(request.data.get("expected_temperature_c", 31.0))
        avg_humidity = float(request.data.get("expected_humidity_pct", 60.0))

        # Load production bill prediction model (or latest ready)
        mv = (
            ModelVersion.objects.filter(
                ml_model__task_type=MLModel.TaskType.BILL_PREDICTION,
                training_status=ModelVersion.TrainingStatus.READY,
            )
            .order_by("-is_production", "-trained_at")
            .first()
        )
        if not mv or not mv.artifact_path:
            return Response(
                {
                    "model_missing": True,
                    "message": "No trained Bill Prediction ML model is available yet. Please ask a Data Scientist or Super Admin to train a regression model first.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Gather consumer's historical records to construct real feature vector
        hist_qs = ConsumptionRecord.objects.filter(consumer=consumer).order_by("reading_date")
        if current_kwh_so_far is not None and float(current_kwh_so_far) > 0:
            avg_daily_in = float(current_kwh_so_far) / max(1, int(request.data.get("elapsed_days", 15)))
        elif hist_qs.exists():
            recent = list(hist_qs.values_list("consumption_kwh", flat=True))[-30:]
            avg_daily_in = sum(recent) / len(recent)
        else:
            avg_daily_in = 8.5

        prev_m = 12 if target_month == 1 else target_month - 1
        prev_y = target_year - 1 if target_month == 1 else target_year
        prev_kwh = float(
            ConsumptionRecord.objects.filter(consumer=consumer, month=prev_m, year=prev_y)
            .aggregate(s=Sum("consumption_kwh"))["s"] or (avg_daily_in * 30.0)
        )

        import math
        from datascience.feature_engineering import CATEGORY_ENCODING
        feature_payload = {
            "month": target_month,
            "month_sin": math.sin(2 * math.pi * target_month / 12.0),
            "month_cos": math.cos(2 * math.pi * target_month / 12.0),
            "reading_days": 30,
            "avg_daily_kwh": avg_daily_in,
            "prev_month_kwh": prev_kwh,
            "rolling_3m_kwh": prev_kwh,
            "avg_temp_c": avg_temp,
            "avg_humidity": avg_humidity,
            "peak_share": 0.42,
            "weekend_share": 0.28,
            "sanctioned_load_kw": consumer.sanctioned_load_kw,
            "household_size": consumer.household_size,
            "category_code": CATEGORY_ENCODING.get(consumer.category, 1),
        }

        try:
            predicted_kwh = predict_monthly_consumption(mv.artifact_path, feature_payload)
        except FileNotFoundError as exc:
            return Response({"message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        tariff = get_active_tariff(consumer.organization_id, consumer.category)
        bill_est = calculate_slab_bill(predicted_kwh, tariff=tariff, category=consumer.category)

        prev_bill = BillingRecord.objects.filter(
            consumer=consumer, bill_type=BillingRecord.BillType.OFFICIAL_UTILITY_BILL
        ).order_by("-billing_year", "-billing_month").first()
        prev_bill_amt = prev_bill.total_amount if prev_bill else None
        pct_vs_prev = (
            round(((bill_est["total_amount"] - prev_bill_amt) / prev_bill_amt) * 100.0, 1)
            if prev_bill_amt and prev_bill_amt > 0
            else None
        )

        # Save prediction history as ESTIMATE_ONLY if requested
        if str(request.data.get("save_estimate", "true")).lower() in ("true", "1", "yes"):
            BillingRecord.objects.create(
                bill_number=f"EST-{consumer.organization.code}-{target_year}{target_month:02d}-{uuid.uuid4().hex[:6].upper()}",
                consumer=consumer,
                organization=consumer.organization,
                tariff_config=tariff,
                billing_month=target_month,
                billing_year=target_year,
                total_units_kwh=bill_est["total_units_kwh"],
                energy_charges=bill_est["energy_charges"],
                fixed_charges=bill_est["fixed_charges"],
                additional_charges=bill_est["additional_charges"],
                subsidy_amount=bill_est["subsidy_amount"],
                tax_amount=bill_est["tax_amount"],
                total_amount=bill_est["total_amount"],
                previous_bill_amount=prev_bill_amt,
                slab_breakdown=bill_est["slab_breakdown"],
                bill_type=BillingRecord.BillType.ESTIMATED_PREDICTION,
                status=BillingRecord.BillStatus.ESTIMATE_ONLY,
                is_anomalous_variation=bool(pct_vs_prev is not None and abs(pct_vs_prev) >= 35.0),
                variation_notes=f"Predicted {pct_vs_prev:+.1f}% vs last official bill" if pct_vs_prev is not None else "",
                is_synthetic_demo=consumer.is_synthetic_demo,
                generated_by=request.user,
            )

        return Response({
            "consumer_id": consumer.consumer_id,
            "consumer_name": consumer.full_name,
            "category": consumer.category,
            "billing_period": f"{target_year}-{target_month:02d}",
            "bill_type": "ESTIMATED_PREDICTION",
            "disclaimer": "This is an ML-estimated bill prediction for planning purposes and NOT an official utility bill.",
            "model_used": {
                "name": mv.ml_model.name,
                "algorithm": mv.ml_model.algorithm,
                "version_tag": mv.version_tag,
            },
            "predicted_consumption_kwh": predicted_kwh,
            "previous_official_bill_amount": prev_bill_amt,
            "change_vs_previous_bill_pct": pct_vs_prev,
            "bill_estimate": bill_est,
        })


class ForecastDemandView(APIView):
    """Run Time-Series Power Demand Forecasting and persist ForecastResult records."""
    permission_classes = [IsAuthenticated, require_permissions("forecast.run")]

    def post(self, request):
        algorithm = request.data.get("algorithm", "GRADIENT_BOOSTING").upper()
        horizon_days = int(request.data.get("horizon_days", 7))
        org_id = request.data.get("organization") or request.user.organization_id

        df = get_scoped_consumption_dataframe(request.user, organization_id=org_id)
        version_tag = f"v{datetime.now().strftime('%Y%m%d%H%M%S')}"
        try:
            result = run_demand_forecast(df, algorithm=algorithm, horizon_days=horizon_days, version_tag=version_tag)
        except InsufficientDataError as exc:
            return Response({"insufficient_data": True, "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        horizon_type = (
            ForecastResult.HorizonType.NEXT_DAY
            if horizon_days == 1
            else ForecastResult.HorizonType.MONTHLY
            if horizon_days >= 28
            else ForecastResult.HorizonType.NEXT_7_DAYS
        )
        org_obj = Organization.objects.filter(id=org_id).first() if org_id else None

        with transaction.atomic():
            ml_model, _ = MLModel.objects.get_or_create(
                task_type=MLModel.TaskType.DEMAND_FORECASTING,
                algorithm=result["algorithm"],
                defaults={
                    "name": f"Power Demand Forecast - {result['algorithm'].replace('_', ' ').title()}",
                    "description": "Time-series grid electricity demand forecasting model.",
                    "created_by": request.user,
                },
            )
            ModelVersion.objects.filter(ml_model__task_type=MLModel.TaskType.DEMAND_FORECASTING).update(is_production=False)
            mv = ModelVersion.objects.create(
                ml_model=ml_model,
                version_tag=version_tag,
                artifact_path=result.get("artifact_path", ""),
                training_sample_count=result["history_days"],
                training_status=ModelVersion.TrainingStatus.READY,
                trained_by=request.user,
                is_production=True,
            )
            for m_name, m_val in result["metrics"].items():
                ModelEvaluationResult.objects.create(model_version=mv, metric_name=m_name, metric_value=float(m_val))

            peak_val = result["peak_demand_forecast"]["predicted_demand_kwh"]
            ForecastResult.objects.filter(organization=org_obj, horizon_type=horizon_type).delete()
            ForecastResult.objects.bulk_create([
                ForecastResult(
                    organization=org_obj,
                    model_version=mv,
                    horizon_type=horizon_type,
                    forecast_date=pt["forecast_date"],
                    predicted_demand_kwh=pt["predicted_demand_kwh"],
                    lower_bound_kwh=pt["lower_bound_kwh"],
                    upper_bound_kwh=pt["upper_bound_kwh"],
                    is_peak_period=(pt["predicted_demand_kwh"] >= peak_val * 0.95),
                )
                for pt in result["forecast_series"]
            ])

        log_audit_event(
            request,
            action="RUN_DEMAND_FORECAST",
            resource_type="ModelVersion",
            resource_id=str(mv.id),
            details={"algorithm": result["algorithm"], "horizon_days": horizon_days, "metrics": result["metrics"]},
        )
        result["model_version_id"] = mv.id
        result["version_tag"] = version_tag
        return Response(result, status=status.HTTP_201_CREATED)


class ForecastResultViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ForecastResultSerializer
    permission_classes = [IsAuthenticated, require_permissions("forecast.view")]
    filterset_fields = ["organization", "horizon_type", "is_peak_period"]

    def get_queryset(self):
        user = self.request.user
        qs = ForecastResult.objects.select_related("organization", "service_area", "model_version__ml_model")
        if user.role_code in (RoleCodes.SUPER_ADMIN, RoleCodes.DATA_SCIENTIST):
            return qs
        if user.organization_id:
            return qs.filter(organization_id=user.organization_id) | qs.filter(organization__isnull=True)
        return qs


class DetectAnomaliesView(APIView):
    """Execute Isolation Forest / LOF / Statistical anomaly detection and persist flagged cases."""
    permission_classes = [IsAuthenticated, require_permissions("anomalies.run", "ml.train")]

    def post(self, request):
        method = request.data.get("method", "ISOLATION_FOREST").upper()
        contamination = float(request.data.get("contamination", 0.05))
        org_id = request.data.get("organization") or request.user.organization_id

        df = get_scoped_consumption_dataframe(request.user, organization_id=org_id)
        version_tag = f"v{datetime.now().strftime('%Y%m%d%H%M%S')}"
        try:
            result = detect_consumption_anomalies(df, method=method, contamination=contamination, version_tag=version_tag)
        except InsufficientDataError as exc:
            return Response({"insufficient_data": True, "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            ml_model, _ = MLModel.objects.get_or_create(
                task_type=MLModel.TaskType.ANOMALY_DETECTION,
                algorithm=result["method"],
                defaults={
                    "name": f"Anomaly Detection - {result['method'].replace('_', ' ').title()}",
                    "description": "Detects abnormal consumption spikes, drops, and meter reading irregularities requiring verification.",
                    "created_by": request.user,
                },
            )
            mv = ModelVersion.objects.create(
                ml_model=ml_model,
                version_tag=version_tag,
                artifact_path=result.get("artifact_path", ""),
                training_sample_count=result["total_records_analyzed"],
                training_status=ModelVersion.TrainingStatus.READY,
                trained_by=request.user,
                is_production=True,
            )
            ModelEvaluationResult.objects.create(
                model_version=mv,
                metric_name="ANOMALY_RATE_PCT",
                metric_value=result["anomaly_rate_pct"],
            )

            consumer_map = {c.consumer_id: c for c in Consumer.objects.prefetch_related("meters").all()}
            created_count = 0
            for item in result["anomalies"][:150]:
                consumer = consumer_map.get(item["consumer_id"])
                if not consumer:
                    continue
                meter = consumer.meters.first()
                if not meter:
                    continue
                # Avoid duplicate open anomaly for same consumer & date & method
                if AnomalyRecord.objects.filter(
                    consumer=consumer, detection_date=item["detection_date"], detection_method=item["detection_method"]
                ).exists():
                    continue
                AnomalyRecord.objects.create(
                    consumer=consumer,
                    meter=meter,
                    consumption_record_id=item["record_id"],
                    model_version=mv,
                    detection_date=item["detection_date"],
                    recorded_kwh=item["recorded_kwh"],
                    expected_kwh=item["expected_kwh"],
                    deviation_pct=item["deviation_pct"],
                    anomaly_score=item["anomaly_score"],
                    detection_method=item["detection_method"],
                    risk_level=item["risk_level"],
                    anomaly_type=item["anomaly_type"],
                    investigation_status=AnomalyRecord.InvestigationStatus.OPEN,
                    notes="Automated indicator flagged for verification.",
                    is_synthetic_demo=consumer.is_synthetic_demo,
                )
                created_count += 1

        log_audit_event(
            request,
            action="RUN_ANOMALY_DETECTION",
            resource_type="ModelVersion",
            resource_id=str(mv.id),
            details={"method": result["method"], "detected": result["anomalies_detected"], "newly_saved": created_count},
        )
        return Response({
            "method": result["method"],
            "total_records_analyzed": result["total_records_analyzed"],
            "anomalies_detected": result["anomalies_detected"],
            "newly_saved_anomalies": created_count,
            "anomaly_rate_pct": result["anomaly_rate_pct"],
            "preview_anomalies": result["anomalies"][:25],
        })


class AnomalyRecordViewSet(viewsets.ModelViewSet):
    serializer_class = AnomalyRecordSerializer
    permission_classes = [IsAuthenticated, HasPermissionCode]
    permission_map = {
        "list": ["anomalies.view", "consumption.view_own"],
        "retrieve": ["anomalies.view", "consumption.view_own"],
        "investigate": "anomalies.investigate",
        "partial_update": "anomalies.investigate",
        "update": "anomalies.investigate",
    }
    filterset_fields = ["risk_level", "investigation_status", "detection_method", "anomaly_type"]
    search_fields = ["consumer__consumer_id", "consumer__full_name", "meter__meter_id"]

    def get_queryset(self):
        allowed_consumers = scope_consumers_queryset(self.request.user, Consumer.objects.all())
        return AnomalyRecord.objects.select_related("consumer", "consumer__service_area", "meter").filter(
            consumer__in=allowed_consumers
        )

    @action(detail=False, methods=["get"])
    def risk_summary(self, request):
        from django.db.models import Count
        qs = self.get_queryset()
        return Response({
            "by_risk": list(qs.values("risk_level").annotate(count=Count("id"))),
            "by_status": list(qs.values("investigation_status").annotate(count=Count("id"))),
        })

    @action(detail=True, methods=["post"])
    def investigate(self, request, pk=None):
        anomaly = self.get_object()
        new_status = request.data.get("investigation_status", AnomalyRecord.InvestigationStatus.UNDER_REVIEW)
        notes = request.data.get("notes", anomaly.notes)
        inspector_id = request.data.get("inspector_id")

        anomaly.investigation_status = new_status
        anomaly.notes = notes
        anomaly.save(update_fields=["investigation_status", "notes", "updated_at"])

        if new_status == AnomalyRecord.InvestigationStatus.INSPECTION_SCHEDULED or inspector_id:
            inspector = (
                User.objects.filter(id=inspector_id).first()
                if inspector_id
                else User.objects.filter(
                    role__code=RoleCodes.FIELD_INSPECTOR, organization=anomaly.consumer.organization, is_active=True
                ).first()
            )
            if inspector:
                InspectionReport.objects.create(
                    anomaly_record=anomaly,
                    consumer=anomaly.consumer,
                    meter=anomaly.meter,
                    inspector=inspector,
                    assigned_by=request.user,
                    scheduled_date=date.today(),
                    status=InspectionReport.StatusChoices.ASSIGNED,
                    remarks=notes or "Scheduled from anomaly investigation.",
                )
                Notification.objects.create(
                    recipient=inspector,
                    organization=anomaly.consumer.organization,
                    title=f"New Meter Inspection Assigned: {anomaly.consumer.consumer_id}",
                    message=f"Anomaly ({anomaly.risk_level} risk, {anomaly.deviation_pct:+.1f}% deviation) requires field verification.",
                    notification_type=Notification.NotificationType.INSPECTION_UPDATE,
                    severity=Notification.Severity.WARNING,
                    related_resource_type="AnomalyRecord",
                    related_resource_id=str(anomaly.id),
                )

        log_audit_event(
            request,
            action="INVESTIGATE_ANOMALY",
            resource_type="AnomalyRecord",
            resource_id=str(anomaly.id),
            details={"status": new_status},
        )
        return Response(AnomalyRecordSerializer(anomaly).data)


class ClusterHouseholdsView(APIView):
    """Run K-Means Household Consumption Clustering."""
    permission_classes = [IsAuthenticated, require_permissions("ml.clustering", "ml.train")]

    def post(self, request):
        n_clusters = int(request.data.get("n_clusters", 4))
        df = get_scoped_consumption_dataframe(request.user, organization_id=request.data.get("organization"))
        version_tag = f"v{datetime.now().strftime('%Y%m%d%H%M%S')}"
        try:
            result = run_household_clustering(df, n_clusters=n_clusters, version_tag=version_tag)
        except InsufficientDataError as exc:
            return Response({"insufficient_data": True, "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            ml_model, _ = MLModel.objects.get_or_create(
                task_type=MLModel.TaskType.HOUSEHOLD_CLUSTERING,
                algorithm="KMEANS",
                defaults={
                    "name": "Household Consumption K-Means Clustering",
                    "description": "Segments households by daily usage, variability, peak ratio, and seasonality.",
                    "created_by": request.user,
                },
            )
            ModelVersion.objects.filter(ml_model__task_type=MLModel.TaskType.HOUSEHOLD_CLUSTERING).update(is_production=False)
            mv = ModelVersion.objects.create(
                ml_model=ml_model,
                version_tag=version_tag,
                artifact_path=result["artifact_path"],
                training_sample_count=result["consumer_count"],
                training_status=ModelVersion.TrainingStatus.READY,
                trained_by=request.user,
                is_production=True,
            )
            ModelEvaluationResult.objects.create(
                model_version=mv,
                metric_name="SILHOUETTE_SCORE",
                metric_value=result["silhouette_score"],
            )
            consumer_map = {c.consumer_id: c for c in Consumer.objects.all()}
            HouseholdClusterResult.objects.all().delete()
            HouseholdClusterResult.objects.bulk_create([
                HouseholdClusterResult(
                    consumer=consumer_map[a["consumer_id"]],
                    model_version=mv,
                    cluster_id=a["cluster_id"],
                    cluster_label=a["cluster_label"],
                    avg_daily_kwh=a["avg_daily_kwh"],
                    peak_ratio=a["peak_ratio"],
                    variance_score=a["variance_score"],
                    seasonal_index=a["seasonal_index"],
                )
                for a in result["assignments"]
                if a["consumer_id"] in consumer_map
            ])

        return Response(result, status=status.HTTP_201_CREATED)


class HouseholdClusterListView(APIView):
    permission_classes = [IsAuthenticated, require_permissions("ml.clustering", "ml.evaluate", "comparison.view_all")]

    def get(self, request):
        allowed_consumers = scope_consumers_queryset(request.user, Consumer.objects.all())
        qs = HouseholdClusterResult.objects.filter(consumer__in=allowed_consumers).select_related("consumer", "model_version")
        return Response(HouseholdClusterResultSerializer(qs, many=True).data)


class InspectionReportViewSet(viewsets.ModelViewSet):
    serializer_class = InspectionReportSerializer
    permission_classes = [IsAuthenticated, HasPermissionCode]
    permission_map = {
        "list": "inspections.view",
        "retrieve": "inspections.view",
        "create": ["inspections.submit", "anomalies.investigate"],
        "update": "inspections.submit",
        "partial_update": "inspections.submit",
        "submit_report": "inspections.submit",
        "escalate": "inspections.submit",
    }
    filterset_fields = ["status", "meter_condition", "escalated_to_discom", "inspector"]
    search_fields = ["consumer__consumer_id", "meter__meter_id", "findings", "remarks"]

    def get_queryset(self):
        user = self.request.user
        allowed_consumers = scope_consumers_queryset(user, Consumer.objects.all())
        qs = InspectionReport.objects.select_related("consumer", "consumer__service_area", "meter", "inspector").filter(
            consumer__in=allowed_consumers
        )
        if user.role_code == RoleCodes.FIELD_INSPECTOR:
            return qs.filter(inspector=user) | qs.filter(consumer__service_area=user.assigned_service_area) if user.assigned_service_area_id else qs.filter(inspector=user)
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        inspector = serializer.validated_data.get("inspector") or user
        report = serializer.save(assigned_by=user, inspector=inspector)
        log_audit_event(self.request, action="CREATE_INSPECTION", resource_type="InspectionReport", resource_id=str(report.id))

    @action(detail=False, methods=["get"])
    def summary(self, request):
        from django.db.models import Count
        qs = self.get_queryset()
        return Response({
            "total": qs.count(),
            "escalated": qs.filter(escalated_to_discom=True).count(),
            "by_status": list(qs.values("status").annotate(count=Count("id"))),
        })

    @action(detail=True, methods=["post"])
    def submit_report(self, request, pk=None):
        report = self.get_object()
        report.meter_condition = request.data.get("meter_condition", report.meter_condition)
        report.observed_reading_kwh = request.data.get("observed_reading_kwh", report.observed_reading_kwh)
        report.findings = request.data.get("findings", report.findings)
        report.remarks = request.data.get("remarks", report.remarks)
        report.inspection_date = request.data.get("inspection_date") or date.today()
        report.status = request.data.get("status", InspectionReport.StatusChoices.COMPLETED)
        escalate = str(request.data.get("escalated_to_discom", "false")).lower() in ("true", "1", "yes")
        if escalate:
            report.escalated_to_discom = True
            report.status = InspectionReport.StatusChoices.ESCALATED
        report.save()

        if report.anomaly_record:
            if report.escalated_to_discom:
                report.anomaly_record.investigation_status = AnomalyRecord.InvestigationStatus.ESCALATED
            elif report.meter_condition in ("DISPLAY_FAULT", "BURNT_OR_DAMAGED"):
                report.anomaly_record.investigation_status = AnomalyRecord.InvestigationStatus.METER_FAULT_CONFIRMED
            elif report.meter_condition == "NORMAL" and report.status == InspectionReport.StatusChoices.COMPLETED:
                report.anomaly_record.investigation_status = AnomalyRecord.InvestigationStatus.VERIFIED_NORMAL
            report.anomaly_record.save(update_fields=["investigation_status", "updated_at"])

        if report.escalated_to_discom:
            admins = User.objects.filter(
                role__code=RoleCodes.DISCOM_ADMIN, organization=report.consumer.organization, is_active=True
            )
            for adm in admins:
                Notification.objects.create(
                    recipient=adm,
                    organization=report.consumer.organization,
                    title=f"Inspection Escalated: {report.consumer.consumer_id}",
                    message=f"Inspector {request.user.username} escalated meter {report.meter.meter_id}: {report.findings}",
                    notification_type=Notification.NotificationType.INSPECTION_UPDATE,
                    severity=Notification.Severity.CRITICAL,
                    related_resource_type="InspectionReport",
                    related_resource_id=str(report.id),
                )

        log_audit_event(
            request,
            action="SUBMIT_INSPECTION_REPORT",
            resource_type="InspectionReport",
            resource_id=str(report.id),
            details={"status": report.status, "escalated": report.escalated_to_discom},
        )
        return Response(InspectionReportSerializer(report).data)
