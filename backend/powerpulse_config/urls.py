from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health_check(_request):
    from django.db import connection
    db_ok = True
    try:
        connection.ensure_connection()
    except Exception:
        db_ok = False
    return JsonResponse({"status": "ok" if db_ok else "degraded", "service": "PowerPulse Intelligence API", "database": db_ok})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/", include("accounts.urls")),
    path("api/", include("consumers.urls")),
    path("api/", include("datasets.urls")),
    path("api/", include("analytics_ml.urls")),
]
