from django.contrib import admin
from .models import (
    AuditLog,
    OperationalDivision,
    Organization,
    Permission,
    Role,
    RolePermission,
    ServiceArea,
    User,
)

admin.site.register([User, Role, Permission, RolePermission, Organization, OperationalDivision, ServiceArea, AuditLog])
