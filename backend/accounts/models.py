"""Normalized RBAC, Organization Hierarchy, User, and Audit Log models."""
import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class RoleCodes(models.TextChoices):
    SUPER_ADMIN = "SUPER_ADMIN", "Super Admin"
    DISCOM_ADMIN = "DISCOM_ADMIN", "DISCOM Admin"
    DATA_SCIENTIST = "DATA_SCIENTIST", "Data Scientist / ML Analyst"
    ELECTRICAL_ENGINEER = "ELECTRICAL_ENGINEER", "Electrical Engineer / Grid Operations Officer"
    BILLING_OFFICER = "BILLING_OFFICER", "Billing Officer"
    FIELD_INSPECTOR = "FIELD_INSPECTOR", "Field Inspector"
    ELECTRICITY_CONSUMER = "ELECTRICITY_CONSUMER", "Electricity Consumer"


class Role(models.Model):
    code = models.CharField(max_length=50, unique=True, db_index=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    is_system_role = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class Permission(models.Model):
    code = models.CharField(max_length=100, unique=True, db_index=True)
    name = models.CharField(max_length=150)
    module = models.CharField(max_length=80, db_index=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["module", "code"]

    def __str__(self):
        return f"{self.code} ({self.module})"


class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="role_permissions")
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE, related_name="permission_roles")
    granted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("role", "permission")

    def __str__(self):
        return f"{self.role.code} -> {self.permission.code}"


class Organization(models.Model):
    """Electricity Distribution Company (DISCOM)."""
    code = models.CharField(max_length=32, unique=True, db_index=True)
    name = models.CharField(max_length=200)
    state = models.CharField(max_length=100)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class OperationalDivision(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="divisions")
    code = models.CharField(max_length=40, db_index=True)
    name = models.CharField(max_length=150)
    district = models.CharField(max_length=120)
    head_name = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("organization", "code")
        ordering = ["organization__code", "name"]

    def __str__(self):
        return f"{self.organization.code}/{self.code} - {self.name}"


class ServiceArea(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="service_areas")
    division = models.ForeignKey(OperationalDivision, on_delete=models.CASCADE, related_name="service_areas")
    code = models.CharField(max_length=40, db_index=True)
    name = models.CharField(max_length=150)
    substation_name = models.CharField(max_length=150, blank=True)
    feeder_code = models.CharField(max_length=60, blank=True)
    pincode = models.CharField(max_length=20, blank=True)
    peak_capacity_kw = models.FloatField(default=5000.0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("organization", "code")
        ordering = ["organization__code", "name"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class User(AbstractUser):
    email = models.EmailField(unique=True, db_index=True)
    phone = models.CharField(max_length=20, blank=True)
    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="users",
        null=True,
        blank=True,
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.SET_NULL,
        related_name="users",
        null=True,
        blank=True,
    )
    assigned_division = models.ForeignKey(
        OperationalDivision,
        on_delete=models.SET_NULL,
        related_name="assigned_users",
        null=True,
        blank=True,
    )
    assigned_service_area = models.ForeignKey(
        ServiceArea,
        on_delete=models.SET_NULL,
        related_name="assigned_users",
        null=True,
        blank=True,
    )
    department = models.CharField(max_length=120, blank=True)
    employee_code = models.CharField(max_length=50, blank=True)
    must_change_password = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    REQUIRED_FIELDS = ["email"]

    class Meta:
        ordering = ["-created_at"]

