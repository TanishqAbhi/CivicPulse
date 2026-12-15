from django.urls import path

from apps.assignments.views import (
    AssignmentDetailView,
    AssignmentListCreateView,
    EscalationDetailView,
    EscalationListView,
)

urlpatterns = [
    path("assignments/", AssignmentListCreateView.as_view(), name="assignment-list"),
    path("assignments/<int:pk>/", AssignmentDetailView.as_view(), name="assignment-detail"),
    path("escalations/", EscalationListView.as_view(), name="escalation-list"),
    path("escalations/<int:pk>/", EscalationDetailView.as_view(), name="escalation-detail"),
]
