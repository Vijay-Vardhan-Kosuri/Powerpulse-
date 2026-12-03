from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    AuditLogViewSet,
    ChangePasswordView,
    ConsumerRegisterView,
    ForgotPasswordView,
    LoginView,
    LogoutView,
    OperationalDivisionViewSet,
    OrganizationViewSet,
    PermissionListView,
    ProfileView,
    PublicOrganizationsView,
    ResetPasswordView,
    RoleViewSet,
    ServiceAreaViewSet,
    UserViewSet,
)

router = DefaultRouter()
router.register("users", UserViewSet, basename="users")
router.register("roles", RoleViewSet, basename="roles")
router.register("organizations", OrganizationViewSet, basename="organizations")
router.register("divisions", OperationalDivisionViewSet, basename="divisions")
router.register("service-areas", ServiceAreaViewSet, basename="service-areas")
router.register("audit-logs", AuditLogViewSet, basename="audit-logs")

urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/register/", ConsumerRegisterView.as_view(), name="auth-register"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="auth-refresh"),
    path("auth/profile/", ProfileView.as_view(), name="auth-profile"),
    path("auth/change-password/", ChangePasswordView.as_view(), name="auth-change-password"),
    path("auth/forgot-password/", ForgotPasswordView.as_view(), name="auth-forgot-password"),
    path("auth/reset-password/", ResetPasswordView.as_view(), name="auth-reset-password"),
    path("auth/public-organizations/", PublicOrganizationsView.as_view(), name="public-organizations"),
    path("permissions/", PermissionListView.as_view(), name="permission-list"),
    path("", include(router.urls)),
]
