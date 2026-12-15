from django.urls import path

from apps.analytics.views import (
    CategoryAnalyticsView,
    DepartmentAnalyticsView,
    OfficerWorkloadAnalyticsView,
    PublicAnalyticsOverviewView,
    RoleDashboardOverviewView,
    TrendsAnalyticsView,
)

urlpatterns = [
    path("analytics/public-overview/", PublicAnalyticsOverviewView.as_view(), name="analytics-public-overview"),
    path("analytics/overview/", RoleDashboardOverviewView.as_view(), name="analytics-overview"),
    path("analytics/categories/", CategoryAnalyticsView.as_view(), name="analytics-categories"),
    path("analytics/departments/", DepartmentAnalyticsView.as_view(), name="analytics-departments"),
    path("analytics/trends/", TrendsAnalyticsView.as_view(), name="analytics-trends"),
    path("analytics/officers/", OfficerWorkloadAnalyticsView.as_view(), name="analytics-officers"),
]
