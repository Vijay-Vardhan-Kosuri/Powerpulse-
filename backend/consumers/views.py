"""Views for Consumer Management, Meters, Consumption Records, Tariffs, and Billing."""
from datetime import date
import uuid

from django.db.models import Sum
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import RoleCodes
from accounts.rbac import HasPermissionCode, log_audit_event, scope_consumers_queryset
from .models import (
    BillingRecord,
    Consumer,
    ConsumptionRecord,
    ElectricityMeter,
    MeterReading,
    TariffConfiguration,
)
from .serializers import (
    BillingRecordSerializer,
    ConsumerSerializer,
    ConsumptionRecordSerializer,
    ElectricityMeterSerializer,
    MeterReadingSerializer,
    TariffConfigurationSerializer,
)
from .services import calculate_slab_bill, get_active_tariff


class ConsumerViewSet(viewsets.ModelViewSet):
    serializer_class = ConsumerSerializer
    permission_classes = [IsAuthenticated, HasPermissionCode]
    permission_map = {
        "list": ["consumers.view_all", "consumers.view_own"],
        "retrieve": ["consumers.view_all", "consumers.view_own"],
        "create": "consumers.manage",
        "update": "consumers.manage",
        "partial_update": "consumers.manage",
        "destroy": "consumers.manage",
        "my_profile": "consumers.view_own",
    }
    search_fields = ["consumer_id", "full_name", "district", "address"]
    filterset_fields = ["organization", "division", "service_area", "category", "is_active", "is_synthetic_demo"]

    def get_queryset(self):
        qs = Consumer.objects.select_related("organization", "division", "service_area").prefetch_related("meters")
        return scope_consumers_queryset(self.request.user, qs)

    def perform_create(self, serializer):
        user = self.request.user
        if user.role_code != RoleCodes.SUPER_ADMIN and user.organization_id:
            consumer = serializer.save(organization=user.organization)
        else:
            consumer = serializer.save()
        if not consumer.meters.exists():
            ElectricityMeter.objects.create(
                meter_id=f"MTR-{consumer.consumer_id}",
                consumer=consumer,
                meter_type="SMART",
                phase="SINGLE_PHASE",
                status="ACTIVE",
            )
        log_audit_event(
            self.request,
            action="CREATE_CONSUMER",
            resource_type="Consumer",
            resource_id=consumer.consumer_id,
        )

    @action(detail=False, methods=["get"])
    def my_profile(self, request):
        consumer = Consumer.objects.filter(user=request.user).select_related(
            "organization", "division", "service_area"
        ).prefetch_related("meters").first()
        if not consumer:
            return Response({"message": "No consumer account linked to this user."}, status=status.HTTP_404_NOT_FOUND)
        return Response(ConsumerSerializer(consumer).data)


class ElectricityMeterViewSet(viewsets.ModelViewSet):
    serializer_class = ElectricityMeterSerializer
    permission_classes = [IsAuthenticated, HasPermissionCode]
    permission_map = {
        "list": ["consumers.view_all", "consumers.view_own"],
        "retrieve": ["consumers.view_all", "consumers.view_own"],
        "create": "consumers.manage",
        "update": "consumers.manage",
        "partial_update": "consumers.manage",
        "destroy": "consumers.manage",
    }
    filterset_fields = ["consumer", "meter_type", "status"]
    search_fields = ["meter_id", "consumer__consumer_id"]

    def get_queryset(self):
        allowed_consumers = scope_consumers_queryset(self.request.user, Consumer.objects.all())
        return ElectricityMeter.objects.select_related("consumer").filter(consumer__in=allowed_consumers)


class TariffConfigurationViewSet(viewsets.ModelViewSet):
    serializer_class = TariffConfigurationSerializer
    permission_classes = [IsAuthenticated, HasPermissionCode]
    permission_map = {
        "list": ["billing.view_all", "billing.view_own", "billing.predict", "billing.manage"],
        "retrieve": ["billing.view_all", "billing.view_own", "billing.predict", "billing.manage"],
        "create": "billing.manage",
        "update": "billing.manage",
        "partial_update": "billing.manage",
        "destroy": "billing.manage",
    }
    filterset_fields = ["organization", "consumer_category", "is_active"]

    def get_queryset(self):
        user = self.request.user
        qs = TariffConfiguration.objects.select_related("organization")
        if user.role_code in (RoleCodes.SUPER_ADMIN, RoleCodes.DATA_SCIENTIST):
            return qs
        if user.organization_id:
            return qs.filter(organization_id=user.organization_id) | qs.filter(organization__isnull=True)
        return qs.filter(organization__isnull=True)


class ConsumptionRecordViewSet(viewsets.ModelViewSet):
    serializer_class = ConsumptionRecordSerializer
    permission_classes = [IsAuthenticated, HasPermissionCode]
    permission_map = {
        "list": ["consumption.view_all", "consumption.view_own"],
        "retrieve": ["consumption.view_all", "consumption.view_own"],
        "create": ["datasets.upload", "consumption.upload_own"],
        "update": "datasets.upload",
        "partial_update": "datasets.upload",
        "destroy": "datasets.upload",
    }
    filterset_fields = ["consumer", "month", "year", "is_peak_hour", "is_weekend", "is_synthetic_demo"]
    search_fields = ["consumer__consumer_id", "consumer__full_name", "meter__meter_id"]

    def get_queryset(self):
        allowed_consumers = scope_consumers_queryset(self.request.user, Consumer.objects.all())
        qs = ConsumptionRecord.objects.select_related(
            "consumer", "consumer__service_area", "meter"
        ).filter(consumer__in=allowed_consumers)

        start_date = self.request.query_params.get("start_date")
        end_date = self.request.query_params.get("end_date")
        category = self.request.query_params.get("category")
        if start_date:
            qs = qs.filter(reading_date__gte=start_date)
        if end_date:
            qs = qs.filter(reading_date__lte=end_date)
        if category:
            qs = qs.filter(consumer__category=category)
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        consumer = serializer.validated_data["consumer"]
        if user.role_code == RoleCodes.ELECTRICITY_CONSUMER and consumer.user_id != user.id:
            raise PermissionDenied("Consumers can only upload personal consumption records.")
        r_date = serializer.validated_data["reading_date"]
        kwh = serializer.validated_data["consumption_kwh"]
        if kwh < 0:
            raise PermissionDenied("Consumption kWh cannot be negative.")
        tariff_rate = serializer.validated_data.get("tariff_rate", 5.5)
        r_time = serializer.validated_data.get("reading_time")
        is_peak = bool(r_time and (18 <= r_time.hour <= 22 or 8 <= r_time.hour <= 11))
        serializer.save(
            day_of_week=r_date.weekday(),
            is_weekend=r_date.weekday() >= 5,
            month=r_date.month,
            year=r_date.year,
            is_peak_hour=is_peak,
            estimated_cost=round(kwh * tariff_rate, 2),
        )


class MeterReadingViewSet(viewsets.ModelViewSet):
    serializer_class = MeterReadingSerializer
    permission_classes = [IsAuthenticated, HasPermissionCode]
    permission_map = {
        "list": ["inspections.view", "consumers.view_all", "consumption.view_own"],
        "retrieve": ["inspections.view", "consumers.view_all", "consumption.view_own"],
        "create": ["inspections.submit", "consumption.upload_own"],
        "update": "inspections.submit",
        "partial_update": "inspections.submit",
        "destroy": "inspections.submit",
    }
    filterset_fields = ["consumer", "meter", "reading_source", "reading_date"]
    search_fields = ["consumer__consumer_id", "meter__meter_id", "remarks"]

    def get_queryset(self):
        allowed_consumers = scope_consumers_queryset(self.request.user, Consumer.objects.all())
        return MeterReading.objects.select_related("consumer", "meter", "recorded_by").filter(
            consumer__in=allowed_consumers
        )

    def perform_create(self, serializer):
        user = self.request.user
        consumer = serializer.validated_data["consumer"]
        if user.role_code == RoleCodes.ELECTRICITY_CONSUMER and consumer.user_id != user.id:
            raise PermissionDenied("Consumers can only submit readings for their own meter.")
        prev_r = serializer.validated_data.get("previous_reading_kwh", 0.0)
        curr_r = serializer.validated_data["current_reading_kwh"]
        units = round(curr_r - prev_r, 2)
        source = (
            MeterReading.SourceChoices.CONSUMER_SELF
            if user.role_code == RoleCodes.ELECTRICITY_CONSUMER
            else MeterReading.SourceChoices.MANUAL_INSPECTOR
        )
        reading = serializer.save(recorded_by=user, units_consumed=units, reading_source=source)
        # Also record daily ConsumptionRecord entry if positive units
        if units > 0:
            ConsumptionRecord.objects.create(
                consumer=consumer,
                meter=reading.meter,
                reading_date=reading.reading_date,
                consumption_kwh=units,
                tariff_rate=5.5,
                estimated_cost=round(units * 5.5, 2),
                day_of_week=reading.reading_date.weekday(),
                is_weekend=reading.reading_date.weekday() >= 5,
                month=reading.reading_date.month,
                year=reading.reading_date.year,
                is_synthetic_demo=consumer.is_synthetic_demo,
            )
        log_audit_event(
            self.request,
            action="RECORD_METER_READING",
            resource_type="MeterReading",
            resource_id=str(reading.id),
            details={"consumer_id": consumer.consumer_id, "units": units},
        )


class BillingRecordViewSet(viewsets.ModelViewSet):
    serializer_class = BillingRecordSerializer
    permission_classes = [IsAuthenticated, HasPermissionCode]
    permission_map = {
        "list": ["billing.view_all", "billing.view_own"],
        "retrieve": ["billing.view_all", "billing.view_own"],
        "create": "billing.manage",
        "update": "billing.manage",
        "partial_update": "billing.manage",
        "destroy": "billing.manage",
        "generate_monthly_bill": "billing.manage",
        "preview_slab_estimate": ["billing.view_all", "billing.view_own", "billing.predict"],
    }
    filterset_fields = ["consumer", "billing_month", "billing_year", "bill_type", "status", "is_anomalous_variation"]
    search_fields = ["bill_number", "consumer__consumer_id", "consumer__full_name"]

    def get_queryset(self):
        allowed_consumers = scope_consumers_queryset(self.request.user, Consumer.objects.all())
        return BillingRecord.objects.select_related("consumer", "organization", "tariff_config").filter(
            consumer__in=allowed_consumers
        )

    @action(detail=False, methods=["post"])
    def generate_monthly_bill(self, request):
        consumer_id = request.data.get("consumer_id")
        month = int(request.data.get("billing_month", date.today().month))
        year = int(request.data.get("billing_year", date.today().year))
        bill_type = request.data.get("bill_type", BillingRecord.BillType.OFFICIAL_UTILITY_BILL)

        allowed = scope_consumers_queryset(request.user, Consumer.objects.all())
        consumer = allowed.filter(id=consumer_id).first() or allowed.filter(consumer_id=consumer_id).first()
        if not consumer:
            return Response({"message": "Consumer not found in your authorized scope."}, status=status.HTTP_404_NOT_FOUND)

        units = request.data.get("units_kwh")
        if units is None:
            agg = ConsumptionRecord.objects.filter(
                consumer=consumer, month=month, year=year
            ).aggregate(total=Sum("consumption_kwh"))
            units = float(agg["total"] or 0.0)
        else:
            units = float(units)

        tariff = get_active_tariff(consumer.organization_id, consumer.category)
        calc = calculate_slab_bill(units, tariff=tariff, category=consumer.category)

        prev_month = 12 if month == 1 else month - 1
        prev_year = year - 1 if month == 1 else year
        prev_bill = BillingRecord.objects.filter(
            consumer=consumer, billing_month=prev_month, billing_year=prev_year
        ).first()
        prev_amount = prev_bill.total_amount if prev_bill else None

        is_anom = False
        notes = ""
        if prev_amount and prev_amount > 0:
            pct_diff = ((calc["total_amount"] - prev_amount) / prev_amount) * 100.0
            if abs(pct_diff) >= 35.0:
                is_anom = True
                notes = f"Bill changed by {pct_diff:+.1f}% compared to {prev_month:02d}/{prev_year}"

        is_estimate = bill_type == BillingRecord.BillType.ESTIMATED_PREDICTION
        bill_prefix = "EST" if is_estimate else "BILL"
        bill_no = f"{bill_prefix}-{consumer.organization.code}-{year}{month:02d}-{uuid.uuid4().hex[:6].upper()}"

        record = BillingRecord.objects.create(
            bill_number=bill_no,
            consumer=consumer,
            organization=consumer.organization,
            tariff_config=tariff,
            billing_month=month,
            billing_year=year,
            total_units_kwh=calc["total_units_kwh"],
            energy_charges=calc["energy_charges"],
            fixed_charges=calc["fixed_charges"],
            additional_charges=calc["additional_charges"],
            subsidy_amount=calc["subsidy_amount"],
            tax_amount=calc["tax_amount"],
            total_amount=calc["total_amount"],
            previous_bill_amount=prev_amount,
            slab_breakdown=calc["slab_breakdown"],
            bill_type=bill_type,
            status=BillingRecord.BillStatus.ESTIMATE_ONLY if is_estimate else BillingRecord.BillStatus.GENERATED,
            is_anomalous_variation=is_anom,
            variation_notes=notes,
            is_synthetic_demo=consumer.is_synthetic_demo,
            generated_by=request.user,
        )
        log_audit_event(
            request,
            action="GENERATE_BILL",
            resource_type="BillingRecord",
            resource_id=record.bill_number,
            details={"consumer_id": consumer.consumer_id, "bill_type": bill_type, "total": record.total_amount},
        )
        return Response(BillingRecordSerializer(record).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"])
    def summary(self, request):
        qs = self.get_queryset()
        official = qs.filter(bill_type=BillingRecord.BillType.OFFICIAL_UTILITY_BILL)
        estimates = qs.filter(bill_type=BillingRecord.BillType.ESTIMATED_PREDICTION)
        return Response({
            "official_count": official.count(),
            "official_total_amount": round(float(official.aggregate(s=Sum("total_amount"))["s"] or 0.0), 2),
            "estimate_count": estimates.count(),
            "anomalous_count": qs.filter(is_anomalous_variation=True).count(),
        })

    @action(detail=False, methods=["post"])
    def preview_slab_estimate(self, request):
        units_kwh = float(request.data.get("units_kwh", 0))
        category = request.data.get("category", "RESIDENTIAL")
        org_id = request.user.organization_id
        tariff = get_active_tariff(org_id, category)
        calc = calculate_slab_bill(units_kwh, tariff=tariff, category=category)
        calc["bill_type"] = "ESTIMATED_PREDICTION"
        calc["disclaimer"] = "Estimated calculation only; not an official utility bill."
        return Response(calc)
