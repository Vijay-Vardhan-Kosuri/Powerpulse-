from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    BillingRecordViewSet,
    ConsumerViewSet,
    ConsumptionRecordViewSet,
    ElectricityMeterViewSet,
    MeterReadingViewSet,
    TariffConfigurationViewSet,
)

router = DefaultRouter()
router.register("consumers", ConsumerViewSet, basename="consumers")
router.register("meters", ElectricityMeterViewSet, basename="meters")
router.register("tariffs", TariffConfigurationViewSet, basename="tariffs")
router.register("consumption-records", ConsumptionRecordViewSet, basename="consumption-records")
router.register("meter-readings", MeterReadingViewSet, basename="meter-readings")
router.register("bills", BillingRecordViewSet, basename="bills")

urlpatterns = [
    path("", include(router.urls)),
]
