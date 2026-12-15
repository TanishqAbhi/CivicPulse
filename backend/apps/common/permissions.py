from rest_framework.permissions import BasePermission


class IsActiveAccount(BasePermission):
    """Ensure the authenticated user has an ACTIVE account status."""

    message = "Your account is not active. Please contact platform support."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and getattr(user, "account_status", None) == "ACTIVE"
        )


class RolePermission(IsActiveAccount):
    allowed_roles = ()

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role in self.allowed_roles


class IsCitizen(RolePermission):
    allowed_roles = ("CITIZEN",)


class IsOfficer(RolePermission):
    allowed_roles = ("OFFICER",)


class IsDeptAdmin(RolePermission):
    allowed_roles = ("DEPT_ADMIN",)


class IsPlatformAdmin(RolePermission):
    allowed_roles = ("PLATFORM_ADMIN",)


class IsDeptOrPlatformAdmin(RolePermission):
    allowed_roles = ("DEPT_ADMIN", "PLATFORM_ADMIN")


class IsStaffMember(RolePermission):
    allowed_roles = ("OFFICER", "DEPT_ADMIN", "PLATFORM_ADMIN")
