from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health_check(_request):
    return JsonResponse({"status": "ok", "service": "PowerPulse Intelligence API"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/", include("accounts.urls")),
    path("api/", include("consumers.urls")),
    path("api/", include("datasets.urls")),
    path("api/", include("analytics_ml.urls")),
]
