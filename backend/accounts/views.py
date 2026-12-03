"""Views for Auth, RBAC, User Management, Organization Hierarchy, and Audit Logs."""
from datetime import timedelta
import uuid

from django.db import transaction
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from consumers.models import Consumer, ElectricityMeter
from .models import (
    AuditLog,
    OperationalDivision,
    Organization,
    PasswordResetToken,
    Permission,
    Role,
    RoleCodes,
    ServiceArea,
    User,
)
from .rbac import HasPermissionCode, IsSuperAdmin, log_audit_event, require_permissions
from .serializers import (
    AuditLogSerializer,
    ChangePasswordSerializer,
    ConsumerRegisterSerializer,
    ForgotPasswordSerializer,
    LoginSerializer,
    OperationalDivisionSerializer,
    OrganizationSerializer,
    PermissionSerializer,
    ProfileUpdateSerializer,
    ResetPasswordSerializer,
    RoleSerializer,
    ServiceAreaSerializer,
    UserManageSerializer,
    UserSummarySerializer,
)


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_sensitive"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            log_audit_event(
                request,
                action="LOGIN_FAILED",
                resource_type="Auth",
                details={"username": request.data.get("username", "")},
                status=AuditLog.StatusChoices.FAILED,
            )
            return Response(
                {"success": False, "message": "Authentication failed.", "errors": serializer.errors},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        data = serializer.validated_data
        user = data["user"]
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        log_audit_event(request, action="LOGIN", resource_type="Auth", resource_id=str(user.id), user=user)
        return Response(
            {
                "access": data["access"],
                "refresh": data["refresh"],
                "user": UserSummarySerializer(user).data,
            }
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except Exception:
                pass
        log_audit_event(request, action="LOGOUT", resource_type="Auth", resource_id=str(request.user.id))
        return Response({"success": True, "message": "Logged out successfully."})


class ConsumerRegisterView(APIView):
    """Public registration endpoint strictly restricted to Electricity Consumer accounts."""
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_sensitive"

    @transaction.atomic
    def post(self, request):
        serializer = ConsumerRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        consumer_role = Role.objects.get(code=RoleCodes.ELECTRICITY_CONSUMER)
        org = Organization.objects.get(id=d["organization_id"])

        user = User.objects.create_user(
            username=d["username"],
            email=d["email"],
            password=d["password"],
            first_name=d["first_name"],
            last_name=d.get("last_name", ""),
            phone=d.get("phone", ""),
            role=consumer_role,
            organization=org,
        )

        # Link to existing unclaimed consumer record or create one
        supplied_cid = d.get("consumer_id", "").strip()
        consumer = None
        if supplied_cid:
            consumer = Consumer.objects.filter(
                consumer_id__iexact=supplied_cid, organization=org, user__isnull=True
            ).first()
            if consumer:
                consumer.user = user
                consumer.save(update_fields=["user"])

        if not consumer:
            default_div = org.divisions.first()
            default_area = org.service_areas.first()
            gen_cid = supplied_cid or f"{org.code}-{10000 + user.id}"
            if Consumer.objects.filter(consumer_id=gen_cid).exists():
                gen_cid = f"{org.code}-{uuid.uuid4().hex[:6].upper()}"
            consumer = Consumer.objects.create(
                consumer_id=gen_cid,
                user=user,
                organization=org,
                division=default_div,
                service_area=default_area,
                full_name=f"{user.first_name} {user.last_name}".strip() or user.username,
                category="RESIDENTIAL",
                household_type=d.get("household_type", "2BHK"),
                state=org.state,
                district=d.get("district") or (default_div.district if default_div else ""),
                address=d.get("address", ""),
                is_synthetic_demo=False,
            )
            ElectricityMeter.objects.create(
                meter_id=f"MTR-{consumer.consumer_id}",
                consumer=consumer,
                meter_type="DIGITAL",
                phase="SINGLE_PHASE",
                status="ACTIVE",
            )

