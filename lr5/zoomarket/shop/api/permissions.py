"""Права доступа REST API по ролям."""
from rest_framework.permissions import BasePermission


class IsCustomer(BasePermission):
    """Покупатель: есть профиль Customer."""
    message = 'Доступно только покупателям.'

    def has_permission(self, request, view):
        return request.user.is_authenticated and hasattr(request.user, 'customer')


class IsStaffOrAdmin(BasePermission):
    """Активный сотрудник или суперпользователь."""
    message = 'Доступно только сотрудникам и администратору.'

    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated:
            return False
        employee = getattr(user, 'employee', None)
        return user.is_superuser or bool(employee and employee.is_active)


class IsAdmin(BasePermission):
    """Администратор (суперпользователь)."""
    message = 'Доступно только администратору.'

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_superuser
