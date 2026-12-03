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

