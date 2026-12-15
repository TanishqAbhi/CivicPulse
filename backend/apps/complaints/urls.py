from django.urls import path

from apps.complaints.views import (
    ComplaintAttachmentUploadView,
    ComplaintCommentListCreateView,
    ComplaintDetailView,
    ComplaintEscalateView,
    ComplaintHistoryView,
    ComplaintListCreateView,
    ComplaintMisuseReportView,
    ComplaintSupportToggleView,
    ComplaintTransitionView,
    DuplicateCheckView,
)

urlpatterns = [
    path("complaints/", ComplaintListCreateView.as_view(), name="complaint-list"),
    path("complaints/check-duplicates/", DuplicateCheckView.as_view(), name="complaint-duplicate-check"),
    path("complaints/<int:pk>/", ComplaintDetailView.as_view(), name="complaint-detail"),
    path("complaints/<int:pk>/attachments/", ComplaintAttachmentUploadView.as_view(), name="complaint-attachments"),
    path("complaints/<int:pk>/support/", ComplaintSupportToggleView.as_view(), name="complaint-support"),
    path("complaints/<int:pk>/comments/", ComplaintCommentListCreateView.as_view(), name="complaint-comments"),
    path("complaints/<int:pk>/history/", ComplaintHistoryView.as_view(), name="complaint-history"),
    path("complaints/<int:pk>/transition/", ComplaintTransitionView.as_view(), name="complaint-transition"),
    path("complaints/<int:pk>/escalate/", ComplaintEscalateView.as_view(), name="complaint-escalate"),
    path("complaints/<int:pk>/report-misuse/", ComplaintMisuseReportView.as_view(), name="complaint-report-misuse"),
]
