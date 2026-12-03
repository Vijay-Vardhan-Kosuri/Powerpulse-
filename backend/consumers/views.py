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
