from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import DatasetUploadViewSet

router = DefaultRouter()
router.register("datasets", DatasetUploadViewSet, basename="datasets")

urlpatterns = [
    path("", include(router.urls)),
]
