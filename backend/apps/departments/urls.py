from django.urls import path

from apps.departments.views import (
    CategoryDetailView,
    CategoryListCreateView,
    DepartmentDetailView,
    DepartmentListCreateView,
    SLAConfigDetailView,
    SLAConfigListCreateView,
)

urlpatterns = [
    path("departments/", DepartmentListCreateView.as_view(), name="department-list"),
    path("departments/<int:pk>/", DepartmentDetailView.as_view(), name="department-detail"),
    path("categories/", CategoryListCreateView.as_view(), name="category-list"),
    path("categories/<int:pk>/", CategoryDetailView.as_view(), name="category-detail"),
    path("sla-configs/", SLAConfigListCreateView.as_view(), name="sla-config-list"),
    path("sla-configs/<int:pk>/", SLAConfigDetailView.as_view(), name="sla-config-detail"),
]
