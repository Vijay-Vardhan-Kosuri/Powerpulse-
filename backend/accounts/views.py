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

        log_audit_event(
            request,
            action="REGISTER_CONSUMER",
            resource_type="User",
            resource_id=str(user.id),
            details={"consumer_id": consumer.consumer_id},
            user=user,
        )
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserSummarySerializer(user).data,
                "consumer_id": consumer.consumer_id,
            },
            status=status.HTTP_201_CREATED,
        )


class PublicOrganizationsView(APIView):
    """Public list of active DISCOM organizations for consumer registration & login portal header."""
    permission_classes = [AllowAny]

    def get(self, request):
        orgs = Organization.objects.filter(is_active=True).values("id", "code", "name", "state")
        return Response(list(orgs))


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSummarySerializer(request.user).data)

    def patch(self, request):
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_audit_event(request, action="UPDATE_PROFILE", resource_type="User", resource_id=str(request.user.id))
        return Response(UserSummarySerializer(request.user).data)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["current_password"]):
            return Response(
                {"success": False, "message": "Current password is incorrect."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.must_change_password = False
        request.user.save(update_fields=["password", "must_change_password"])
        log_audit_event(request, action="CHANGE_PASSWORD", resource_type="User", resource_id=str(request.user.id))
        return Response({"success": True, "message": "Password changed successfully."})


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_sensitive"

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(email__iexact=serializer.validated_data["email"], is_active=True).first()
        token_value = None
        if user:
            token_obj = PasswordResetToken.objects.create(
                user=user,
                token=uuid.uuid4().hex,
                expires_at=timezone.now() + timedelta(minutes=30),
            )
            token_value = token_obj.token
            log_audit_event(request, action="FORGOT_PASSWORD_REQUEST", resource_type="User", resource_id=str(user.id), user=user)
        # In DEBUG mode return reset_token so academic/local workflows can test full reset flow without external SMTP
        payload = {
            "success": True,
            "message": "If an active account exists with that email, a password reset token has been generated.",
        }
        if token_value and request.META.get("SERVER_NAME", "") in ("localhost", "127.0.0.1", "testserver", ""):
            payload["reset_token_preview"] = token_value
        return Response(payload)


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_sensitive"

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token_obj = PasswordResetToken.objects.filter(token=serializer.validated_data["token"]).first()
        if not token_obj or not token_obj.is_valid():
            return Response(
                {"success": False, "message": "Reset token is invalid or expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = token_obj.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        token_obj.used_at = timezone.now()
        token_obj.save(update_fields=["used_at"])
        log_audit_event(request, action="RESET_PASSWORD", resource_type="User", resource_id=str(user.id), user=user)
        return Response({"success": True, "message": "Password has been reset successfully."})


class UserViewSet(viewsets.ModelViewSet):
    serializer_class = UserManageSerializer
    permission_classes = [IsAuthenticated, HasPermissionCode]
    permission_map = {
        "list": "users.view",
        "retrieve": "users.view",
        "create": "users.manage",
        "update": "users.manage",
        "partial_update": "users.manage",
        "destroy": "users.manage",
        "toggle_active": "users.manage",
    }
    search_fields = ["username", "email", "first_name", "last_name", "employee_code"]
    filterset_fields = ["role__code", "organization", "is_active"]

    def get_queryset(self):
        user = self.request.user
        qs = User.objects.select_related("role", "organization", "assigned_division", "assigned_service_area")
        if user.role_code == RoleCodes.SUPER_ADMIN:
            return qs
        if user.role_code == RoleCodes.DISCOM_ADMIN and user.organization_id:
            return qs.filter(organization_id=user.organization_id).exclude(role__code=RoleCodes.SUPER_ADMIN)
        return qs.filter(id=user.id)

    def perform_create(self, serializer):
        created = serializer.save()
        log_audit_event(
            self.request,
            action="CREATE_USER",
            resource_type="User",
            resource_id=str(created.id),
            details={"username": created.username, "role": created.role_code},
        )

    def perform_update(self, serializer):
        target = self.get_object()
        if target.role_code == RoleCodes.SUPER_ADMIN and self.request.user.role_code != RoleCodes.SUPER_ADMIN:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Cannot modify Super Admin user.")
        updated = serializer.save()
        log_audit_event(
            self.request,
            action="UPDATE_USER",
            resource_type="User",
            resource_id=str(updated.id),
            details={"username": updated.username, "role": updated.role_code},
        )

    def destroy(self, request, *args, **kwargs):
        target = self.get_object()
        if target.id == request.user.id:
            return Response({"message": "Cannot delete your own account."}, status=status.HTTP_400_BAD_REQUEST)
        if target.role_code == RoleCodes.SUPER_ADMIN and request.user.role_code != RoleCodes.SUPER_ADMIN:
            return Response({"message": "Cannot delete Super Admin."}, status=status.HTTP_403_FORBIDDEN)
        tid = str(target.id)
        uname = target.username
        target.delete()
        log_audit_event(request, action="DELETE_USER", resource_type="User", resource_id=tid, details={"username": uname})
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def toggle_active(self, request, pk=None):
        target = self.get_object()
        if target.id == request.user.id:
            return Response({"message": "Cannot deactivate yourself."}, status=status.HTTP_400_BAD_REQUEST)
        target.is_active = not target.is_active
        target.save(update_fields=["is_active"])
        log_audit_event(
            request,
            action="TOGGLE_USER_ACTIVE",
            resource_type="User",
            resource_id=str(target.id),
            details={"is_active": target.is_active},
        )
        return Response(UserManageSerializer(target).data)


class RoleViewSet(viewsets.ModelViewSet):
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [IsAuthenticated, HasPermissionCode]
    permission_map = {
        "list": ["roles.view", "users.view"],
        "retrieve": ["roles.view", "users.view"],
        "create": "roles.manage",
        "update": "roles.manage",
        "partial_update": "roles.manage",
        "destroy": "roles.manage",
    }

    def perform_create(self, serializer):
        role = serializer.save()
        log_audit_event(self.request, action="CREATE_ROLE", resource_type="Role", resource_id=str(role.id), details={"code": role.code})

    def perform_update(self, serializer):
        role = serializer.save()
        log_audit_event(self.request, action="UPDATE_ROLE_PERMISSIONS", resource_type="Role", resource_id=str(role.id), details={"code": role.code})

    def destroy(self, request, *args, **kwargs):
        role = self.get_object()
        if role.is_system_role:
            return Response({"message": "Built-in system roles cannot be deleted."}, status=status.HTTP_400_BAD_REQUEST)
        return super().destroy(request, *args, **kwargs)


class PermissionListView(APIView):
    permission_classes = [IsAuthenticated, require_permissions("roles.view", "roles.manage")]

    def get(self, request):
        perms = Permission.objects.all()
        return Response(PermissionSerializer(perms, many=True).data)


class OrganizationViewSet(viewsets.ModelViewSet):
    serializer_class = OrganizationSerializer
    permission_classes = [IsAuthenticated, HasPermissionCode]
    permission_map = {
        "list": "organizations.view",
        "retrieve": "organizations.view",
        "create": "organizations.manage",
        "update": "organizations.manage",
        "partial_update": "organizations.manage",
        "destroy": "organizations.manage",
    }
    search_fields = ["code", "name", "state"]

    def get_queryset(self):
        user = self.request.user
        if user.role_code in (RoleCodes.SUPER_ADMIN, RoleCodes.DATA_SCIENTIST):
            return Organization.objects.all()
        if user.organization_id:
            return Organization.objects.filter(id=user.organization_id)
        return Organization.objects.none()

    def perform_create(self, serializer):
        org = serializer.save()
        log_audit_event(self.request, action="CREATE_ORGANIZATION", resource_type="Organization", resource_id=str(org.id))


class OperationalDivisionViewSet(viewsets.ModelViewSet):
    serializer_class = OperationalDivisionSerializer
    permission_classes = [IsAuthenticated, HasPermissionCode]
    permission_map = {
        "list": ["organizations.view", "consumers.view_all", "service_areas.manage"],
        "retrieve": ["organizations.view", "consumers.view_all", "service_areas.manage"],
        "create": "service_areas.manage",
        "update": "service_areas.manage",
        "partial_update": "service_areas.manage",
        "destroy": "service_areas.manage",
    }
    filterset_fields = ["organization", "district", "is_active"]

    def get_queryset(self):
        user = self.request.user
        qs = OperationalDivision.objects.select_related("organization")
        if user.role_code in (RoleCodes.SUPER_ADMIN, RoleCodes.DATA_SCIENTIST):
            return qs
        if user.organization_id:
            return qs.filter(organization_id=user.organization_id)
        return qs.none()

    def perform_create(self, serializer):
        user = self.request.user
        if user.role_code != RoleCodes.SUPER_ADMIN and user.organization_id:
            obj = serializer.save(organization=user.organization)
        else:
            obj = serializer.save()
        log_audit_event(self.request, action="CREATE_DIVISION", resource_type="OperationalDivision", resource_id=str(obj.id))


class ServiceAreaViewSet(viewsets.ModelViewSet):
    serializer_class = ServiceAreaSerializer
    permission_classes = [IsAuthenticated, HasPermissionCode]
    permission_map = {
        "list": ["organizations.view", "consumers.view_all", "service_areas.manage"],
        "retrieve": ["organizations.view", "consumers.view_all", "service_areas.manage"],
        "create": "service_areas.manage",
        "update": "service_areas.manage",
        "partial_update": "service_areas.manage",
        "destroy": "service_areas.manage",
    }
    filterset_fields = ["organization", "division", "is_active"]
    search_fields = ["code", "name", "substation_name", "feeder_code"]

    def get_queryset(self):
        user = self.request.user
        qs = ServiceArea.objects.select_related("organization", "division")
        if user.role_code in (RoleCodes.SUPER_ADMIN, RoleCodes.DATA_SCIENTIST):
            return qs
        if user.organization_id:
            return qs.filter(organization_id=user.organization_id)
        return qs.none()

    def perform_create(self, serializer):
        user = self.request.user
        if user.role_code != RoleCodes.SUPER_ADMIN and user.organization_id:
            obj = serializer.save(organization=user.organization)
        else:
            obj = serializer.save()
        log_audit_event(self.request, action="CREATE_SERVICE_AREA", resource_type="ServiceArea", resource_id=str(obj.id))


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated, IsSuperAdmin]
    filterset_fields = ["action", "resource_type", "status", "role_snapshot"]
    search_fields = ["username_snapshot", "action", "resource_type", "resource_id"]
