from django.urls import path

from apps.audit.views import (
    AuditLogListView,
    MisuseReportDetailView,
    MisuseReportListView,
)

urlpatterns = [
    path("admin/audit-logs/", AuditLogListView.as_view(), name="admin-audit-logs"),
    path("admin/misuse-reports/", MisuseReportListView.as_view(), name="admin-misuse-list"),
    path("admin/misuse-reports/<int:pk>/", MisuseReportDetailView.as_view(), name="admin-misuse-detail"),
]
