"""Dashboard, Consumption Analytics, Household Comparison, Recommendations, Reports, Notifications & Settings Views."""
from datetime import date
from django.db.models import Avg, Count, Max, Sum
from django.db.models.functions import ExtractWeek, TruncMonth
import pandas as pd
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import AuditLog, Organization, RoleCodes, ServiceArea
from accounts.rbac import HasPermissionCode, IsSuperAdmin, log_audit_event, require_permissions, scope_consumers_queryset
from consumers.models import BillingRecord, Consumer, ConsumptionRecord
from consumers.services import calculate_slab_bill, get_active_tariff
from datasets.models import DatasetUpload
from datascience.recommendations import generate_consumer_recommendations

from .models import (
    AnomalyRecord,
    EnergyRecommendation,
    ForecastResult,
    InspectionReport,
    ModelVersion,
    Notification,
    SystemConfiguration,
)
from .serializers import (
    EnergyRecommendationSerializer,
    ModelVersionSerializer,
    NotificationSerializer,
    SystemConfigurationSerializer,
)
from .services import export_records_response, get_scoped_consumption_dataframe


class DashboardSummaryView(APIView):
    """Dynamic role-specific dashboard powered exclusively by live database records."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        role = user.role_code
        allowed_consumers = scope_consumers_queryset(user, Consumer.objects.all())
        scoped_records = ConsumptionRecord.objects.filter(consumer__in=allowed_consumers)
        scoped_anomalies = AnomalyRecord.objects.filter(consumer__in=allowed_consumers)
        scoped_bills = BillingRecord.objects.filter(consumer__in=allowed_consumers)

        # Common latest month baseline from actual DB records
        latest_record = scoped_records.order_by("-reading_date").first()
        ref_year = latest_record.year if latest_record else date.today().year
        ref_month = latest_record.month if latest_record else date.today().month

        total_kwh = float(scoped_records.aggregate(s=Sum("consumption_kwh"))["s"] or 0.0)
        consumer_count = allowed_consumers.count()
        avg_household_kwh = round(total_kwh / consumer_count, 2) if consumer_count else 0.0
        open_anomaly_count = scoped_anomalies.filter(
            investigation_status__in=["OPEN", "UNDER_REVIEW", "INSPECTION_SCHEDULED", "ESCALATED"]
        ).count()

        latest_forecasts = ForecastResult.objects.filter(
            forecast_date__gte=date.today()
        ).order_by("forecast_date")
        if not latest_forecasts.exists():
            latest_forecasts = ForecastResult.objects.order_by("-forecast_date")[:7]

        forecast_list = list(latest_forecasts[:30])
        predicted_monthly_demand = round(sum(f.predicted_demand_kwh for f in forecast_list[:7]) * (30.0 / max(1, min(7, len(forecast_list)))), 2) if forecast_list else 0.0
        peak_demand_forecast = round(max((f.predicted_demand_kwh for f in forecast_list), default=0.0), 2)

        # Monthly trend (last 12 available months)
        monthly_qs = (
            scoped_records.values("year", "month")
            .annotate(total_kwh=Sum("consumption_kwh"), avg_kwh=Avg("consumption_kwh"))
            .order_by("year", "month")
        )
        monthly_trend = [
            {
                "period": f"{m['year']}-{m['month']:02d}",
                "total_kwh": round(float(m["total_kwh"] or 0), 2),
                "avg_kwh": round(float(m["avg_kwh"] or 0), 2),
            }
            for m in monthly_qs
        ][-12:]

        # Area-wise consumption (privacy safe: aggregated by area)
        area_qs = (
            scoped_records.values("consumer__service_area__name")
            .annotate(total_kwh=Sum("consumption_kwh"), consumers=Count("consumer", distinct=True))
            .order_by("-total_kwh")[:10]
        )
        area_breakdown = [
            {
                "service_area": a["consumer__service_area__name"] or "Unassigned",
                "total_kwh": round(float(a["total_kwh"] or 0), 2),
                "consumers": a["consumers"],
            }
            for a in area_qs
        ]

        unread_notifications = Notification.objects.filter(recipient=user, is_read=False).count()

        if role == RoleCodes.SUPER_ADMIN:
            prod_models = ModelVersion.objects.filter(is_production=True).select_related("ml_model").prefetch_related("evaluations")
            recent_activities = list(
                AuditLog.objects.values("id", "username_snapshot", "role_snapshot", "action", "resource_type", "status", "created_at")[:10]
            )
            return Response({
                "role": role,
                "reference_period": f"{ref_year}-{ref_month:02d}",
                "kpis": {
                    "total_consumers": consumer_count,
                    "total_organizations": Organization.objects.filter(is_active=True).count(),
                    "total_datasets": DatasetUpload.objects.count(),
                    "total_records": scoped_records.count(),
                    "total_consumption_kwh": round(total_kwh, 2),
                    "avg_household_consumption_kwh": avg_household_kwh,
                    "predicted_monthly_demand_kwh": predicted_monthly_demand,
                    "peak_demand_forecast_kwh": peak_demand_forecast,
                    "current_anomaly_count": open_anomaly_count,
                },
                "model_performance_summary": ModelVersionSerializer(prod_models, many=True).data,
                "recent_activities": recent_activities,
                "monthly_trend": monthly_trend,
                "area_breakdown": area_breakdown,
                "unread_notifications": unread_notifications,
            })

        if role == RoleCodes.DISCOM_ADMIN:
            high_consumers = list(
                scoped_records.filter(year=ref_year, month=ref_month)
                .values("consumer__consumer_id", "consumer__full_name", "consumer__category", "consumer__service_area__name")
                .annotate(monthly_kwh=Sum("consumption_kwh"))
                .order_by("-monthly_kwh")[:8]
            )
            return Response({
                "role": role,
                "organization": user.organization.name if user.organization else "All Organizations",
                "reference_period": f"{ref_year}-{ref_month:02d}",
                "kpis": {
                    "total_consumers": consumer_count,
                    "total_service_areas": ServiceArea.objects.filter(organization=user.organization).count() if user.organization else 0,
                    "total_consumption_kwh": round(total_kwh, 2),
                    "avg_household_consumption_kwh": avg_household_kwh,
                    "predicted_monthly_demand_kwh": predicted_monthly_demand,
                    "peak_demand_forecast_kwh": peak_demand_forecast,
                    "abnormal_alerts_count": open_anomaly_count,
                    "pending_inspections": InspectionReport.objects.filter(consumer__in=allowed_consumers, status__in=["ASSIGNED", "IN_PROGRESS", "ESCALATED"]).count(),
                },
                "area_breakdown": area_breakdown,
                "monthly_trend": monthly_trend,
                "high_consumption_households": [
                    {
                        "consumer_id": h["consumer__consumer_id"],
                        "full_name": h["consumer__full_name"],
                        "category": h["consumer__category"],
                        "service_area": h["consumer__service_area__name"] or "N/A",
                        "monthly_kwh": round(float(h["monthly_kwh"] or 0), 2),
                    }
                    for h in high_consumers
                ],
                "unread_notifications": unread_notifications,
            })

        if role == RoleCodes.DATA_SCIENTIST:
            all_models = ModelVersion.objects.select_related("ml_model").prefetch_related("evaluations")[:12]
            return Response({
                "role": role,
                "kpis": {
                    "total_datasets": DatasetUpload.objects.count(),
                    "completed_datasets": DatasetUpload.objects.filter(status="COMPLETED").count(),
                    "total_records": scoped_records.count(),
                    "trained_model_versions": ModelVersion.objects.filter(training_status="READY").count(),
                    "production_models": ModelVersion.objects.filter(is_production=True).count(),
                    "anomalies_flagged": scoped_anomalies.count(),
                    "peak_demand_forecast_kwh": peak_demand_forecast,
                },
                "recent_models": ModelVersionSerializer(all_models, many=True).data,
                "monthly_trend": monthly_trend,
                "unread_notifications": unread_notifications,
            })

        if role == RoleCodes.ELECTRICAL_ENGINEER:
            high_risk_areas = list(
                scoped_anomalies.filter(risk_level__in=["HIGH", "CRITICAL"])
                .values("consumer__service_area__name")
                .annotate(alert_count=Count("id"), avg_deviation=Avg("deviation_pct"))
                .order_by("-alert_count")[:8]
            )
            return Response({
                "role": role,
                "kpis": {
                    "total_consumption_kwh": round(total_kwh, 2),
                    "predicted_monthly_demand_kwh": predicted_monthly_demand,
                    "peak_demand_forecast_kwh": peak_demand_forecast,
                    "active_anomalies": open_anomaly_count,
                    "critical_alerts": scoped_anomalies.filter(risk_level="CRITICAL", investigation_status="OPEN").count(),
                    "monitored_service_areas": len(area_breakdown),
                },
                "area_breakdown": area_breakdown,
                "monthly_trend": monthly_trend,
                "high_risk_areas": [
                    {
                        "service_area": r["consumer__service_area__name"] or "Unassigned",
                        "alert_count": r["alert_count"],
                        "avg_deviation_pct": round(float(r["avg_deviation"] or 0), 1),
                    }
                    for r in high_risk_areas
                ],
                "unread_notifications": unread_notifications,
            })

        if role == RoleCodes.BILLING_OFFICER:
            total_billed = float(scoped_bills.filter(bill_type=BillingRecord.BillType.OFFICIAL_UTILITY_BILL).aggregate(s=Sum("total_amount"))["s"] or 0.0)
            anomalous_bills = scoped_bills.filter(is_anomalous_variation=True).count()
            return Response({
                "role": role,
                "reference_period": f"{ref_year}-{ref_month:02d}",
                "kpis": {
                    "total_consumers": consumer_count,
                    "total_official_bills": scoped_bills.filter(bill_type=BillingRecord.BillType.OFFICIAL_UTILITY_BILL).count(),
                    "total_billed_amount": round(total_billed, 2),
                    "estimated_predictions_count": scoped_bills.filter(bill_type=BillingRecord.BillType.ESTIMATED_PREDICTION).count(),
                    "anomalous_bill_variations": anomalous_bills,
                    "total_consumption_kwh": round(total_kwh, 2),
                },
                "monthly_trend": monthly_trend,
                "unread_notifications": unread_notifications,
            })

        if role == RoleCodes.FIELD_INSPECTOR:
            my_inspections = InspectionReport.objects.filter(inspector=user)
            return Response({
                "role": role,
                "assigned_service_area": user.assigned_service_area.name if user.assigned_service_area else "Organization-wide",
                "kpis": {
                    "assigned_consumers": consumer_count,
                    "open_anomalies_in_area": open_anomaly_count,
                    "assigned_inspections": my_inspections.filter(status="ASSIGNED").count(),
                    "in_progress_inspections": my_inspections.filter(status="IN_PROGRESS").count(),
                    "completed_inspections": my_inspections.filter(status="COMPLETED").count(),
                    "escalated_cases": my_inspections.filter(escalated_to_discom=True).count(),
                },
                "recent_anomalies": list(
                    scoped_anomalies.values("id", "consumer__consumer_id", "detection_date", "recorded_kwh", "expected_kwh", "risk_level", "investigation_status")[:8]
                ),
                "unread_notifications": unread_notifications,
            })

        # ELECTRICITY_CONSUMER strict personal dashboard
        consumer = allowed_consumers.first()
        if not consumer:
            return Response({
                "role": role,
                "message": "No electricity consumer profile is linked to this account yet.",
                "kpis": {},
                "monthly_trend": [],
                "recommendations": [],
                "unread_notifications": unread_notifications,
            })

        curr_kwh = float(scoped_records.filter(year=ref_year, month=ref_month).aggregate(s=Sum("consumption_kwh"))["s"] or 0.0)
        prev_m = 12 if ref_month == 1 else ref_month - 1
        prev_y = ref_year - 1 if ref_month == 1 else ref_year
        prev_kwh = float(scoped_records.filter(year=prev_y, month=prev_m).aggregate(s=Sum("consumption_kwh"))["s"] or 0.0)
        pct_change = round(((curr_kwh - prev_kwh) / prev_kwh) * 100.0, 1) if prev_kwh > 0 else 0.0

        tariff = get_active_tariff(consumer.organization_id, consumer.category)
        est_bill = calculate_slab_bill(curr_kwh, tariff=tariff, category=consumer.category)

        # Predicted monthly consumption from latest estimate or daily run-rate
        days_in_ref = scoped_records.filter(year=ref_year, month=ref_month).values("reading_date").distinct().count()
        predicted_month_kwh = round((curr_kwh / days_in_ref) * 30.0, 2) if 0 < days_in_ref < 28 else round(curr_kwh, 2)

        recs = EnergyRecommendation.objects.filter(consumer=consumer)[:5]
        if not recs.exists():
            df_c = get_scoped_consumption_dataframe(user)
            peer_avg = float(
                ConsumptionRecord.objects.filter(consumer__category=consumer.category)
                .aggregate(avg=Avg("consumption_kwh"))["avg"] or 0.0
            )
            gen = generate_consumer_recommendations(df_c, peer_avg_daily_kwh=peer_avg, category=consumer.category)
            for item in gen:
                EnergyRecommendation.objects.create(consumer=consumer, **item)
            recs = EnergyRecommendation.objects.filter(consumer=consumer)[:5]

        return Response({
            "role": role,
            "consumer_id": consumer.consumer_id,
            "consumer_name": consumer.full_name,
            "reference_period": f"{ref_year}-{ref_month:02d}",
            "kpis": {
                "current_month_consumption_kwh": round(curr_kwh, 2),
                "previous_month_consumption_kwh": round(prev_kwh, 2),
                "month_over_month_change_pct": pct_change,
                "estimated_current_bill": est_bill["total_amount"],
                "predicted_monthly_consumption_kwh": predicted_month_kwh,
                "open_anomaly_alerts": open_anomaly_count,
            },
            "estimated_bill_breakdown": est_bill,
            "monthly_trend": monthly_trend,
            "recommendations": EnergyRecommendationSerializer(recs, many=True).data,
            "unread_notifications": unread_notifications,
        })


class ConsumptionAnalyticsView(APIView):
    """Comprehensive electricity consumption analytics across time, geography, and categories."""
    permission_classes = [IsAuthenticated, require_permissions("analytics.view", "consumption.view_own")]

    def get(self, request):
        user = request.user
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        category = request.query_params.get("category")
        org_id = request.query_params.get("organization")

        df = get_scoped_consumption_dataframe(
            user, organization_id=org_id, start_date=start_date, end_date=end_date, category=category
        )
        if df.empty:
            return Response({
                "empty": True,
                "message": "No consumption records matched the selected filters.",
                "daily": [], "weekly": [], "monthly": [], "yearly": [],
                "by_area": [], "by_district": [], "by_category": [],
                "seasonal": [], "weekday_vs_weekend": [], "heatmap": [], "top_households": [],
            })

        df["reading_date"] = pd.to_datetime(df["reading_date"])
        df["week"] = df["reading_date"].dt.to_period("W").astype(str)
        df["year_month"] = df["reading_date"].dt.strftime("%Y-%m")

        daily = [
            {"date": str(d.date()), "total_kwh": round(float(v), 2)}
            for d, v in df.groupby("reading_date")["consumption_kwh"].sum().sort_index().items()
        ][-90:]

        weekly = [
            {"week": str(w), "total_kwh": round(float(v), 2)}
            for w, v in df.groupby("week")["consumption_kwh"].sum().items()
        ][-26:]

        monthly = [
            {"period": str(m), "total_kwh": round(float(r["sum"]), 2), "avg_kwh": round(float(r["mean"]), 2)}
            for m, r in df.groupby("year_month")["consumption_kwh"].agg(["sum", "mean"]).sort_index().iterrows()
        ]

        yearly = [
            {"year": int(y), "total_kwh": round(float(v), 2)}
            for y, v in df.groupby("year")["consumption_kwh"].sum().sort_index().items()
        ]

        # Seasonal grouping (India utility seasons: Winter Dec-Feb, Summer Mar-May, Monsoon Jun-Sep, Post-Monsoon Oct-Nov)
        def _season(m):
            if m in (12, 1, 2):
                return "Winter"
            if m in (3, 4, 5):
                return "Summer"
            if m in (6, 7, 8, 9):
                return "Monsoon"
            return "Post-Monsoon"

        df["season"] = df["month"].map(_season)
        seasonal = [
            {"season": s, "total_kwh": round(float(r["sum"]), 2), "avg_kwh": round(float(r["mean"]), 2)}
            for s, r in df.groupby("season")["consumption_kwh"].agg(["sum", "mean"]).iterrows()
        ]

        weekday_vs_weekend = [
            {
                "segment": "Weekend" if bool(w) else "Weekday",
                "total_kwh": round(float(r["sum"]), 2),
                "avg_kwh": round(float(r["mean"]), 2),
            }
            for w, r in df.groupby("is_weekend")["consumption_kwh"].agg(["sum", "mean"]).iterrows()
        ]

        # Heatmap: Day of Week (0..6) vs Month (1..12)
        day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        hm_grp = df.groupby(["day_of_week", "month"])["consumption_kwh"].mean().reset_index()
        heatmap = [
            {
                "day_of_week": int(r["day_of_week"]),
                "day_name": day_names[int(r["day_of_week"]) % 7],
                "month": int(r["month"]),
                "avg_kwh": round(float(r["consumption_kwh"]), 2),
            }
            for _, r in hm_grp.iterrows()
        ]

        is_consumer = user.role_code == RoleCodes.ELECTRICITY_CONSUMER
        by_area = [] if is_consumer else [
            {"service_area": str(a or "Unassigned"), "total_kwh": round(float(v), 2)}
            for a, v in df.groupby("service_area")["consumption_kwh"].sum().sort_values(ascending=False).items()
        ]
        by_district = [] if is_consumer else [
            {"district": str(d or "Unknown"), "total_kwh": round(float(v), 2)}
            for d, v in df.groupby("district")["consumption_kwh"].sum().sort_values(ascending=False).items()
        ]
        by_category = [] if is_consumer else [
            {"category": str(c), "total_kwh": round(float(r["sum"]), 2), "avg_kwh": round(float(r["mean"]), 2)}
            for c, r in df.groupby("consumer_category")["consumption_kwh"].agg(["sum", "mean"]).iterrows()
        ]
        top_households = [] if is_consumer else [
            {
                "consumer_id": str(cid),
                "consumer_name": str(r["consumer_name"]),
                "category": str(r["consumer_category"]),
                "total_kwh": round(float(r["sum"]), 2),
                "avg_kwh": round(float(r["mean"]), 2),
            }
            for cid, r in (
                df.groupby("consumer_id")
                .agg(sum=("consumption_kwh", "sum"), mean=("consumption_kwh", "mean"), consumer_name=("consumer_name", "first"), consumer_category=("consumer_category", "first"))
                .sort_values("sum", ascending=False)
                .head(12)
                .iterrows()
            )
        ]

        return Response({
            "empty": False,
            "date_bounds": {"start": str(df["reading_date"].min().date()), "end": str(df["reading_date"].max().date())},
            "total_records": int(len(df)),
            "total_kwh": round(float(df["consumption_kwh"].sum()), 2),
            "avg_kwh": round(float(df["consumption_kwh"].mean()), 2),
            "daily": daily,
            "weekly": weekly,
            "monthly": monthly,
            "yearly": yearly,
            "by_area": by_area,
            "by_district": by_district,
            "by_category": by_category,
            "seasonal": seasonal,
            "weekday_vs_weekend": weekday_vs_weekend,
            "heatmap": heatmap,
            "top_households": top_households,
        })


class HouseholdComparisonView(APIView):
    """Compare households (staff) or compare personal household vs anonymized area/category benchmarks (consumer)."""
    permission_classes = [IsAuthenticated, require_permissions("comparison.view_all", "comparison.view_own")]

    def get(self, request):
        user = request.user
        is_consumer = user.role_code == RoleCodes.ELECTRICITY_CONSUMER

        if is_consumer:
            consumer = Consumer.objects.filter(user=user).select_related("service_area", "organization").first()
            if not consumer:
                return Response({"message": "No linked consumer profile."}, status=status.HTTP_404_NOT_FOUND)

            own_qs = ConsumptionRecord.objects.filter(consumer=consumer)
            own_monthly = list(
                own_qs.values("year", "month").annotate(my_kwh=Sum("consumption_kwh")).order_by("year", "month")
            )
            cat_monthly_qs = (
                ConsumptionRecord.objects.filter(
                    consumer__organization_id=consumer.organization_id,
                    consumer__category=consumer.category,
                )
                .values("year", "month")
                .annotate(total=Sum("consumption_kwh"), c_count=Count("consumer", distinct=True))
            )
            cat_lookup = {
                (r["year"], r["month"]): round(float(r["total"] or 0) / max(1, r["c_count"]), 2)
                for r in cat_monthly_qs
            }
            area_monthly_qs = (
                ConsumptionRecord.objects.filter(consumer__service_area=consumer.service_area)
                .values("year", "month")
                .annotate(total=Sum("consumption_kwh"), c_count=Count("consumer", distinct=True))
            ) if consumer.service_area_id else []
            area_lookup = {
                (r["year"], r["month"]): round(float(r["total"] or 0) / max(1, r["c_count"]), 2)
                for r in area_monthly_qs
            }

            series = [
                {
                    "period": f"{m['year']}-{m['month']:02d}",
                    "my_kwh": round(float(m["my_kwh"] or 0), 2),
                    "category_avg_kwh": cat_lookup.get((m["year"], m["month"]), 0.0),
                    "area_avg_kwh": area_lookup.get((m["year"], m["month"]), 0.0),
                }
                for m in own_monthly
            ]
            return Response({
                "mode": "CONSUMER_BENCHMARK",
                "consumer_id": consumer.consumer_id,
                "category": consumer.category,
                "service_area": consumer.service_area.name if consumer.service_area else "N/A",
                "monthly_comparison": series,
            })

        # Staff mode: compare selected households, areas, categories, high vs efficient households
        selected_ids = request.query_params.get("consumer_ids", "")
        id_list = [s.strip() for s in selected_ids.split(",") if s.strip()]
        allowed_consumers = scope_consumers_queryset(user, Consumer.objects.all())

        household_stats = list(
            ConsumptionRecord.objects.filter(consumer__in=allowed_consumers)
            .values(
                "consumer__id",
                "consumer__consumer_id",
                "consumer__full_name",
                "consumer__category",
                "consumer__household_type",
                "consumer__service_area__name",
            )
            .annotate(
                total_kwh=Sum("consumption_kwh"),
                avg_daily_kwh=Avg("consumption_kwh"),
                peak_kwh=Max("consumption_kwh"),
            )
            .order_by("-total_kwh")
        )

        selected_series = []
        if id_list:
            sel_qs = ConsumptionRecord.objects.filter(
                consumer__in=allowed_consumers, consumer__consumer_id__in=id_list
            ).values("consumer__consumer_id", "year", "month").annotate(total_kwh=Sum("consumption_kwh")).order_by("year", "month")
            selected_series = [
                {
                    "consumer_id": r["consumer__consumer_id"],
                    "period": f"{r['year']}-{r['month']:02d}",
                    "total_kwh": round(float(r["total_kwh"] or 0), 2),
                }
                for r in sel_qs
            ]

        formatted = [
            {
                "id": h["consumer__id"],
                "consumer_id": h["consumer__consumer_id"],
                "full_name": h["consumer__full_name"],
                "category": h["consumer__category"],
                "household_type": h["consumer__household_type"],
                "service_area": h["consumer__service_area__name"] or "Unassigned",
                "total_kwh": round(float(h["total_kwh"] or 0), 2),
                "avg_daily_kwh": round(float(h["avg_daily_kwh"] or 0), 2),
                "peak_daily_kwh": round(float(h["peak_kwh"] or 0), 2),
            }
            for h in household_stats
        ]

        return Response({
            "mode": "STAFF_COMPARISON",
            "households": formatted,
            "high_consumption_households": formatted[:8],
            "energy_efficient_households": list(reversed(formatted[-8:])) if formatted else [],
            "selected_monthly_series": selected_series,
        })


class EnergyRecommendationViewSet(viewsets.ModelViewSet):
    serializer_class = EnergyRecommendationSerializer
    permission_classes = [IsAuthenticated, HasPermissionCode]
    permission_map = {
        "list": "recommendations.view",
        "retrieve": "recommendations.view",
        "refresh": "recommendations.view",
        "acknowledge": "recommendations.view",
    }
    filterset_fields = ["consumer", "priority", "category", "is_acknowledged"]

    def get_queryset(self):
        allowed_consumers = scope_consumers_queryset(self.request.user, Consumer.objects.all())
        return EnergyRecommendation.objects.select_related("consumer").filter(consumer__in=allowed_consumers)

    @action(detail=False, methods=["post"])
    def refresh(self, request):
        allowed_consumers = scope_consumers_queryset(request.user, Consumer.objects.all())
        cid = request.data.get("consumer_id")
        if cid:
            target = allowed_consumers.filter(consumer_id=cid).first() or allowed_consumers.filter(id=cid).first()
            targets = [target] if target else []
        else:
            targets = list(allowed_consumers[:25])

        created_count = 0
        for consumer in targets:
            qs = ConsumptionRecord.objects.filter(consumer=consumer).values(
                "reading_date", "consumption_kwh", "is_peak_hour", "temperature_c"
            )
            df = pd.DataFrame.from_records(qs)
            peer_avg = float(
                ConsumptionRecord.objects.filter(consumer__category=consumer.category)
                .aggregate(avg=Avg("consumption_kwh"))["avg"] or 0.0
            )
            has_anom = AnomalyRecord.objects.filter(
                consumer=consumer, investigation_status__in=["OPEN", "UNDER_REVIEW"]
            ).exists()
            recs = generate_consumer_recommendations(
                df, peer_avg_daily_kwh=peer_avg, category=consumer.category, has_open_anomaly=has_anom
            )
            EnergyRecommendation.objects.filter(consumer=consumer, is_acknowledged=False).delete()
            for r in recs:
                EnergyRecommendation.objects.create(consumer=consumer, **r)
                created_count += 1

        return Response({"success": True, "recommendations_generated": created_count})

    @action(detail=True, methods=["post"])
    def acknowledge(self, request, pk=None):
        rec = self.get_object()
        rec.is_acknowledged = True
        rec.save(update_fields=["is_acknowledged"])
        return Response(EnergyRecommendationSerializer(rec).data)


SUPPORTED_REPORT_TYPES = {
    "monthly_consumption", "consumer_consumption", "area_consumption",
    "bill_predictions", "anomaly_detection", "demand_forecasting",
    "ml_performance", "energy_recommendations",
}


class ReportsExportView(APIView):
    """Generate and export structured reports in CSV, Excel, or PDF."""
    permission_classes = [IsAuthenticated, require_permissions("reports.generate", "billing.view_all", "analytics.view")]

    def get(self, request):
        report_type = request.query_params.get("report_type", "monthly_consumption")
        file_format = request.query_params.get("file_format", "csv")
        allowed_consumers = scope_consumers_queryset(request.user, Consumer.objects.all())

        if report_type == "consumer_consumption":
            rows = list(
                ConsumptionRecord.objects.filter(consumer__in=allowed_consumers)
                .values("consumer__consumer_id", "consumer__full_name", "consumer__category", "consumer__service_area__name")
                .annotate(total_kwh=Sum("consumption_kwh"), avg_daily_kwh=Avg("consumption_kwh"), records=Count("id"))
                .order_by("-total_kwh")
            )
            title = "Consumer-wise Electricity Consumption Report"
        elif report_type == "area_consumption":
            rows = list(
                ConsumptionRecord.objects.filter(consumer__in=allowed_consumers)
                .values("consumer__service_area__code", "consumer__service_area__name", "consumer__district")
                .annotate(total_kwh=Sum("consumption_kwh"), consumers=Count("consumer", distinct=True))
                .order_by("-total_kwh")
            )
            title = "Area-wise Electricity Consumption Report"
        elif report_type == "bill_predictions":
            rows = list(
                BillingRecord.objects.filter(consumer__in=allowed_consumers)
                .values(
                    "bill_number", "consumer__consumer_id", "billing_year", "billing_month",
                    "total_units_kwh", "energy_charges", "fixed_charges", "subsidy_amount",
                    "tax_amount", "total_amount", "bill_type", "status", "is_anomalous_variation",
                )
            )
            title = "Monthly Electricity Billing & Prediction Report"
        elif report_type == "anomaly_detection":
            rows = list(
                AnomalyRecord.objects.filter(consumer__in=allowed_consumers)
                .values(
                    "consumer__consumer_id", "meter__meter_id", "detection_date",
                    "recorded_kwh", "expected_kwh", "deviation_pct", "anomaly_score",
                    "detection_method", "risk_level", "anomaly_type", "investigation_status",
                )
            )
            title = "Abnormal Electricity Consumption Detection Report"
        elif report_type == "demand_forecasting":
            rows = list(
                ForecastResult.objects.select_related("model_version__ml_model")
                .values(
                    "forecast_date", "horizon_type", "model_version__ml_model__algorithm",
                    "predicted_demand_kwh", "actual_demand_kwh", "lower_bound_kwh", "upper_bound_kwh", "is_peak_period",
                )[:200]
            )
            title = "Power Demand Forecasting Report"
        elif report_type == "ml_performance":
            rows = [
                {
                    "model": mv.ml_model.name,
                    "task_type": mv.ml_model.task_type,
                    "algorithm": mv.ml_model.algorithm,
                    "version": mv.version_tag,
                    "samples": mv.training_sample_count,
                    "is_production": mv.is_production,
                    "metrics": "; ".join(f"{e.metric_name}={e.metric_value}" for e in mv.evaluations.all()),
                    "trained_at": str(mv.trained_at.date()),
                }
                for mv in ModelVersion.objects.select_related("ml_model").prefetch_related("evaluations")
            ]
            title = "Machine Learning Model Performance Report"
        elif report_type == "energy_recommendations":
            rows = list(
                EnergyRecommendation.objects.filter(consumer__in=allowed_consumers)
                .values(
                    "consumer__consumer_id", "title", "category", "priority",
                    "estimated_savings_kwh", "estimated_savings_pct", "relevant_period", "reason",
                )
            )
            title = "Energy-Saving Recommendations Report"
        else:
            rows = list(
                ConsumptionRecord.objects.filter(consumer__in=allowed_consumers)
                .values("year", "month")
                .annotate(total_kwh=Sum("consumption_kwh"), avg_kwh=Avg("consumption_kwh"), active_consumers=Count("consumer", distinct=True))
                .order_by("year", "month")
            )
            title = "Monthly Electricity Consumption Report"

        log_audit_event(
            request,
            action="EXPORT_REPORT",
            resource_type="Report",
            resource_id=report_type,
            details={"format": file_format, "row_count": len(rows)},
        )
        return export_records_response(title=title, rows=rows, file_format=file_format, filename_prefix=f"powerpulse_{report_type}")


class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["is_read", "notification_type", "severity"]

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user)

    @action(detail=True, methods=["post"])
    def mark_read(self, request, pk=None):
        notif = self.get_object()
        notif.is_read = True
        notif.save(update_fields=["is_read"])
        return Response(NotificationSerializer(notif).data)

    @action(detail=False, methods=["post"])
    def mark_all_read(self, request):
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        return Response({"success": True})


class SystemConfigurationViewSet(viewsets.ModelViewSet):
    queryset = SystemConfiguration.objects.all()
    serializer_class = SystemConfigurationSerializer
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def perform_update(self, serializer):
        cfg = serializer.save(updated_by=self.request.user)
        log_audit_event(self.request, action="UPDATE_SYSTEM_CONFIG", resource_type="SystemConfiguration", resource_id=cfg.key)
