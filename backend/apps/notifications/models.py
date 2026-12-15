from django.conf import settings
from django.db import models


class Notification(models.Model):
    """Database-backed in-application notifications for citizens and staff."""

    class NotificationType(models.TextChoices):
        COMPLAINT_SUBMITTED = "COMPLAINT_SUBMITTED", "Complaint Submitted"
        COMPLAINT_ACCEPTED = "COMPLAINT_ACCEPTED", "Complaint Accepted"
        OFFICER_ASSIGNED = "OFFICER_ASSIGNED", "Officer Assigned"
        WORK_STARTED = "WORK_STARTED", "Work Started"
        EVIDENCE_SUBMITTED = "EVIDENCE_SUBMITTED", "Evidence Submitted"
        COMPLAINT_RESOLVED = "COMPLAINT_RESOLVED", "Complaint Resolved"
        COMPLAINT_REOPENED = "COMPLAINT_REOPENED", "Complaint Reopened"
        COMPLAINT_ESCALATED = "COMPLAINT_ESCALATED", "Complaint Escalated"
        SLA_OVERDUE = "SLA_OVERDUE", "SLA Overdue"
        GENERAL = "GENERAL", "General"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    complaint = models.ForeignKey(
        "complaints.Complaint",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications",
    )
    notification_type = models.CharField(
        max_length=32,
        choices=NotificationType.choices,
        default=NotificationType.GENERAL,
    )
    title = models.CharField(max_length=180)
    message = models.TextField()
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "created_at"], name="idx_notif_rec_read"),
        ]

    def __str__(self):
        return f"Notification({self.recipient_id}): {self.title}"
