from django.contrib import admin
from .models import (
    AnomalyRecord,
    EnergyRecommendation,
    ForecastResult,
    HouseholdClusterResult,
    InspectionReport,
    MLModel,
    ModelEvaluationResult,
    ModelVersion,
    Notification,
    SystemConfiguration,
)

admin.site.register([
    MLModel,
    ModelVersion,
    ModelEvaluationResult,
    ForecastResult,
    AnomalyRecord,
    HouseholdClusterResult,
    InspectionReport,
    EnergyRecommendation,
    Notification,
    SystemConfiguration,
])
