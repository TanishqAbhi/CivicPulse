from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.accounts.models import User
from apps.audit.services import record_audit_log
from apps.common.permissions import IsDeptOrPlatformAdmin, IsPlatformAdmin
from apps.departments.models import Department, DepartmentCategory, SLAConfiguration
from apps.departments.serializers import (
    DepartmentCategorySerializer,
    DepartmentSerializer,
    SLAConfigurationSerializer,
)


class DepartmentListCreateView(generics.ListCreateAPIView):
    serializer_class = DepartmentSerializer
    pagination_class = None

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsPlatformAdmin()]

    def get_queryset(self):
        qs = Department.objects.all()
        if (
            not self.request.user.is_authenticated
            or self.request.user.role != User.Role.PLATFORM_ADMIN
        ):
            qs = qs.filter(is_active=True)
        return qs.order_by("name")

    def perform_create(self, serializer):
        dept = serializer.save()
        record_audit_log(
            actor=self.request.user,
            action="DEPARTMENT_CREATED",
            target_type="Department",
            target_id=dept.id,
            summary=f"Department created: {dept.name} ({dept.code})",
            request=self.request,
        )


class DepartmentDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = DepartmentSerializer
    queryset = Department.objects.all()

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsPlatformAdmin()]

    def perform_update(self, serializer):
        dept = serializer.save()
        record_audit_log(
            actor=self.request.user,
            action="DEPARTMENT_UPDATED",
            target_type="Department",
            target_id=dept.id,
            summary=f"Department updated: {dept.name}",
            request=self.request,
        )


class CategoryListCreateView(generics.ListCreateAPIView):
    serializer_class = DepartmentCategorySerializer
    pagination_class = None

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsDeptOrPlatformAdmin()]

    def get_queryset(self):
        qs = DepartmentCategory.objects.select_related("default_department")
        if (
            not self.request.user.is_authenticated
            or self.request.user.role not in (User.Role.DEPT_ADMIN, User.Role.PLATFORM_ADMIN)
        ):
            qs = qs.filter(is_active=True)
        return qs.order_by("display_order", "name")

    def create(self, request, *args, **kwargs):
        data = request.data.copy()
        if request.user.role == User.Role.DEPT_ADMIN:
            managed_dept = getattr(getattr(request.user, "profile", None), "managed_department_id", None)
            if not managed_dept:
                return Response(
                    {"detail": "Department admin is not linked to a department."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            data["default_department"] = managed_dept
        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        category = serializer.save()
        record_audit_log(
            actor=request.user,
            action="CATEGORY_CREATED",
            target_type="DepartmentCategory",
            target_id=category.id,
            summary=f"Category created: {category.name}",
            request=request,
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class CategoryDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = DepartmentCategorySerializer
    queryset = DepartmentCategory.objects.select_related("default_department")

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsDeptOrPlatformAdmin()]

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if request.user.role == User.Role.DEPT_ADMIN:
            managed_dept = getattr(getattr(request.user, "profile", None), "managed_department_id", None)
            if instance.default_department_id != managed_dept:
                return Response(
                    {"detail": "You can only update categories belonging to your department."},
                    status=status.HTTP_403_FORBIDDEN,
                )
        return super().update(request, *args, **kwargs)


class SLAConfigListCreateView(generics.ListCreateAPIView):
    serializer_class = SLAConfigurationSerializer
    pagination_class = None

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsDeptOrPlatformAdmin()]

    def get_queryset(self):
        qs = SLAConfiguration.objects.select_related("department", "category")
        if self.request.user.is_authenticated and self.request.user.role == User.Role.DEPT_ADMIN:
            managed_dept = getattr(getattr(self.request.user, "profile", None), "managed_department_id", None)
            return qs.filter(department_id=managed_dept) | qs.filter(department__isnull=True)
        return qs

    def create(self, request, *args, **kwargs):
        data = request.data.copy()
        if request.user.role == User.Role.DEPT_ADMIN:
            managed_dept = getattr(getattr(request.user, "profile", None), "managed_department_id", None)
            if not managed_dept:
                return Response(
                    {"detail": "Department admin is not linked to a department."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            data["department"] = managed_dept
        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        config = serializer.save()
        record_audit_log(
            actor=request.user,
            action="SLA_CONFIG_CREATED",
            target_type="SLAConfiguration",
            target_id=config.id,
            summary=f"SLA config created for priority {config.priority} ({config.resolution_hours}h)",
            request=request,
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class SLAConfigDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = SLAConfigurationSerializer
    permission_classes = [IsDeptOrPlatformAdmin]
    queryset = SLAConfiguration.objects.select_related("department", "category")

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if request.user.role == User.Role.DEPT_ADMIN:
            managed_dept = getattr(getattr(request.user, "profile", None), "managed_department_id", None)
            if instance.department_id != managed_dept:
                return Response(
                    {"detail": "You can only update SLA configurations for your department."},
                    status=status.HTTP_403_FORBIDDEN,
                )
        response = super().update(request, *args, **kwargs)
        record_audit_log(
            actor=request.user,
            action="SLA_CONFIG_UPDATED",
            target_type="SLAConfiguration",
            target_id=instance.id,
            summary=f"SLA config #{instance.id} updated.",
            request=request,
        )
        return response
