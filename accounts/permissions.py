from rest_framework.permissions import BasePermission

from .models import Role


class IsAdminRole(BasePermission):
    message = "الصلاحية دي للمدير بس."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role == Role.ADMIN)


class IsStaffOrAdmin(BasePermission):
    message = "الصلاحية دي للموظفين والمديرين بس."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role in (Role.STAFF, Role.ADMIN))
