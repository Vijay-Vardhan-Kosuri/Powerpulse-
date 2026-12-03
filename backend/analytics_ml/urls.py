from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views_dashboard import (
    ConsumptionAnalyticsView,
    DashboardSummaryView,
    EnergyRecommendationViewSet,
    HouseholdComparisonView,
    NotificationViewSet,
    ReportsExportView,
    SystemConfigurationViewSet,
)
from .views_ml import (
    AnomalyRecordViewSet,
    ClusterHouseholdsView,
    DetectAnomaliesView,
    EDAView,
    ForecastDemandView,
    ForecastResultViewSet,
    HouseholdClusterListView,
    InspectionReportViewSet,
    MLModelViewSet,
    PredictBillView,
    TrainBillModelView,
)

router = DefaultRouter()
router.register("ml/models", MLModelViewSet, basename="ml-models")
router.register("forecasts", ForecastResultViewSet, basename="forecasts")
router.register("anomalies", AnomalyRecordViewSet, basename="anomalies")
router.register("inspections", InspectionReportViewSet, basename="inspections")
router.register("recommendations", EnergyRecommendationViewSet, basename="recommendations")
router.register("notifications", NotificationViewSet, basename="notifications")
router.register("system-settings", SystemConfigurationViewSet, basename="system-settings")

urlpatterns = [
    path("dashboard/summary/", DashboardSummaryView.as_view(), name="dashboard-summary"),
    path("analytics/consumption/", ConsumptionAnalyticsView.as_view(), name="consumption-analytics"),
    path("analytics/household-comparison/", HouseholdComparisonView.as_view(), name="household-comparison"),
    path("ml/eda/", EDAView.as_view(), name="ml-eda"),
    path("ml/train-bill-model/", TrainBillModelView.as_view(), name="ml-train-bill"),
    path("ml/predict-bill/", PredictBillView.as_view(), name="ml-predict-bill"),
    path("ml/forecast-demand/", ForecastDemandView.as_view(), name="ml-forecast-demand"),
    path("ml/detect-anomalies/", DetectAnomaliesView.as_view(), name="ml-detect-anomalies"),
    path("ml/cluster-households/", ClusterHouseholdsView.as_view(), name="ml-cluster-households"),
    path("ml/clusters/", HouseholdClusterListView.as_view(), name="ml-clusters-list"),
    path("reports/export/", ReportsExportView.as_view(), name="reports-export"),
    path("", include(router.urls)),
]
