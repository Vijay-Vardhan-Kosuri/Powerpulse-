"""Serializers for Authentication, RBAC, Organizations, Users, and Audit Logs."""
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    AuditLog,
    OperationalDivision,
    Organization,
    Permission,
    Role,
    RoleCodes,
    RolePermission,
    ServiceArea,
    User,
    UserRoleAssignment,
)


class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ["id", "code", "name", "module", "description"]


class RoleSerializer(serializers.ModelSerializer):
    permissions = serializers.SerializerMethodField()
    permission_codes = serializers.ListField(
        child=serializers.CharField(), write_only=True, required=False
    )
    user_count = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = [
            "id",
            "code",
            "name",
            "description",
            "is_system_role",
            "is_active",
            "permissions",
            "permission_codes",
            "user_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["is_system_role", "created_at", "updated_at"]

    def get_permissions(self, obj):
        perms = Permission.objects.filter(permission_roles__role=obj).order_by("module", "code")
        return PermissionSerializer(perms, many=True).data

    def get_user_count(self, obj):
        return obj.users.count()

    def create(self, validated_data):
        perm_codes = validated_data.pop("permission_codes", [])
        validated_data["is_system_role"] = False
        role = Role.objects.create(**validated_data)
        self._sync_permissions(role, perm_codes)
        return role

    def update(self, instance, validated_data):
        perm_codes = validated_data.pop("permission_codes", None)
        if instance.is_system_role and "code" in validated_data and validated_data["code"] != instance.code:
            raise serializers.ValidationError({"code": "System role code cannot be changed."})
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if perm_codes is not None:
            self._sync_permissions(instance, perm_codes)
        return instance

    def _sync_permissions(self, role, perm_codes):
        perms = Permission.objects.filter(code__in=perm_codes)
        RolePermission.objects.filter(role=role).delete()
        RolePermission.objects.bulk_create(
            [RolePermission(role=role, permission=p) for p in perms]
        )


class OrganizationSerializer(serializers.ModelSerializer):
    division_count = serializers.IntegerField(source="divisions.count", read_only=True)
    consumer_count = serializers.IntegerField(source="consumers.count", read_only=True)

    class Meta:
        model = Organization
        fields = [
            "id", "code", "name", "state", "contact_email", "contact_phone",
            "address", "is_active", "division_count", "consumer_count", "created_at", "updated_at",
        ]


class OperationalDivisionSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True)

    class Meta:
        model = OperationalDivision
        fields = [
            "id", "organization", "organization_name", "code", "name",
            "district", "head_name", "is_active", "created_at",
        ]


class ServiceAreaSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    division_name = serializers.CharField(source="division.name", read_only=True)

    class Meta:
        model = ServiceArea
        fields = [
            "id", "organization", "organization_name", "division", "division_name",
            "code", "name", "substation_name", "feeder_code", "pincode",
            "peak_capacity_kw", "is_active", "created_at",
        ]


class UserSummarySerializer(serializers.ModelSerializer):
    role_code = serializers.CharField(read_only=True)
    role_name = serializers.CharField(source="role.name", read_only=True)
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    organization_code = serializers.CharField(source="organization.code", read_only=True)
    division_name = serializers.CharField(source="assigned_division.name", read_only=True)
    service_area_name = serializers.CharField(source="assigned_service_area.name", read_only=True)
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "username", "email", "first_name", "last_name", "phone",
            "role", "role_code", "role_name", "organization", "organization_name",
            "organization_code", "assigned_division", "division_name",
            "assigned_service_area", "service_area_name", "department", "employee_code",
            "is_active", "must_change_password", "last_login", "created_at", "permissions",
        ]

    def get_permissions(self, obj):
        return obj.get_permission_codes()


class UserManageSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, min_length=8)
    role_code = serializers.CharField(source="role.code", read_only=True)
    role_name = serializers.CharField(source="role.name", read_only=True)
    organization_name = serializers.CharField(source="organization.name", read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "username", "email", "password", "first_name", "last_name", "phone",
            "role", "role_code", "role_name", "organization", "organization_name",
            "assigned_division", "assigned_service_area", "department", "employee_code",
            "is_active", "must_change_password", "created_at",
        ]
        read_only_fields = ["created_at"]

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        actor = request.user if request else None
        target_role = attrs.get("role") or (self.instance.role if self.instance else None)
        target_org = attrs.get("organization") if "organization" in attrs else (self.instance.organization if self.instance else None)

        if actor and actor.role_code != RoleCodes.SUPER_ADMIN:
            if target_role and target_role.code in (RoleCodes.SUPER_ADMIN, RoleCodes.DISCOM_ADMIN, RoleCodes.DATA_SCIENTIST):
                raise serializers.ValidationError(
                    {"role": "Only Super Admin can create or assign administrative or data-science roles."}
                )
            if actor.role_code == RoleCodes.DISCOM_ADMIN:
                if target_org and target_org.id != actor.organization_id:
                    raise serializers.ValidationError(
                        {"organization": "DISCOM Admin can only manage users within their assigned organization."}
                    )
                if not target_org:
                    attrs["organization"] = actor.organization
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        if not password:
            raise serializers.ValidationError({"password": "Password is required when creating a user."})
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        if user.role:
            request = self.context.get("request")
            UserRoleAssignment.objects.create(
                user=user,
                role=user.role,
                assigned_by=request.user if request else None,
                notes="Created via user management",
            )
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        old_role = instance.role
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if password:
            instance.set_password(password)
        instance.save()
        if instance.role and instance.role != old_role:
            request = self.context.get("request")
            UserRoleAssignment.objects.create(
                user=instance,
                role=instance.role,
                assigned_by=request.user if request else None,
                notes="Updated role via user management",
            )
        return instance


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        username_or_email = attrs.get("username", "").strip()
        password = attrs.get("password", "")

        user = authenticate(username=username_or_email, password=password)
        if not user and "@" in username_or_email:
            matched = User.objects.filter(email__iexact=username_or_email).first()
            if matched:
                user = authenticate(username=matched.username, password=password)

        if not user:
            raise serializers.ValidationError("Invalid username/email or password.")
        if not user.is_active:
            raise serializers.ValidationError("This user account has been deactivated.")
        if not user.role:
            raise serializers.ValidationError("No RBAC role assigned to this account. Contact administrator.")

        refresh = RefreshToken.for_user(user)
        return {
            "user": user,
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        }


class ConsumerRegisterSerializer(serializers.Serializer):
    """Public registration strictly limited to Electricity Consumer accounts."""
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    organization_id = serializers.IntegerField()
    consumer_id = serializers.CharField(max_length=50, required=False, allow_blank=True)
    household_type = serializers.CharField(max_length=40, required=False, default="2BHK")
    district = serializers.CharField(max_length=100, required=False, allow_blank=True)
    address = serializers.CharField(max_length=300, required=False, allow_blank=True)

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("Username is already registered.")
        return value

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Email is already registered.")
        return value

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate_organization_id(self, value):
        if not Organization.objects.filter(id=value, is_active=True).exists():
            raise serializers.ValidationError("Selected electricity distribution organization does not exist.")
        return value


class ProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "phone", "department"]


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_new_password(self, value):
        validate_password(value)
        return value


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ResetPasswordSerializer(serializers.Serializer):
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_new_password(self, value):
        validate_password(value)
        return value


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = [
            "id", "user", "username_snapshot", "role_snapshot", "action",
            "resource_type", "resource_id", "ip_address", "details", "status", "created_at",
        ]
