from django.conf import settings
from django.db import models


class ComplaintAssignment(models.Model):
    """Tracks officer assignment lifecycle, inspection notes, and estimated completion."""

    class AssignmentStatus(models.TextChoices):
        PENDING_ACCEPTANCE = "PENDING_ACCEPTANCE", "Pending Acceptance"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"
        REASSIGNED = "REASSIGNED", "Reassigned"
        COMPLETED = "COMPLETED", "Completed"

    complaint = models.ForeignKey(
        "complaints.Complaint",
        on_delete=models.CASCADE,
        related_name="assignments",
    )
    officer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="officer_assignments",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="delegated_assignments",
    )
    status = models.CharField(
        max_length=24,
        choices=AssignmentStatus.choices,
        default=AssignmentStatus.PENDING_ACCEPTANCE,
    )
    rejection_reason = models.TextField(blank=True)
    inspection_notes = models.TextField(blank=True)
    estimated_completion_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    assigned_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-assigned_at"]
        indexes = [
            models.Index(fields=["officer", "is_active", "status"], name="idx_assign_officer_active"),
            models.Index(fields=["complaint", "is_active"], name="idx_assign_cmp_active"),
        ]

    def __str__(self):
        return f"{self.complaint.reference_number} -> {self.officer_id} ({self.status})"


class ComplaintStatusHistory(models.Model):
    """Immutable audit timeline of every complaint status transition."""

    complaint = models.ForeignKey(
        "complaints.Complaint",
        on_delete=models.CASCADE,
        related_name="status_history",
    )
    previous_status = models.CharField(max_length=24, blank=True)
    new_status = models.CharField(max_length=24)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="status_changes",
    )
    reason = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name_plural = "Complaint status histories"
        indexes = [
            models.Index(fields=["complaint", "created_at"], name="idx_history_cmp_created"),
        ]

    def __str__(self):
        return f"{self.complaint.reference_number}: {self.previous_status} -> {self.new_status}"


class Escalation(models.Model):
    """Tracks SLA breaches, repeated reopenings, and manual administrative escalations."""

    class TriggerType(models.TextChoices):
        SLA_BREACH = "SLA_BREACH", "SLA Breach"
        MANUAL_ADMIN = "MANUAL_ADMIN", "Manual Admin Escalation"
        REOPEN_THRESHOLD = "REOPEN_THRESHOLD", "Repeated Reopen"

    class EscalationStatus(models.TextChoices):
        OPEN = "OPEN", "Open"
        ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged"
        RESOLVED = "RESOLVED", "Resolved"

    complaint = models.ForeignKey(
        "complaints.Complaint",
        on_delete=models.CASCADE,
        related_name="escalations",
    )
    escalation_level = models.PositiveSmallIntegerField(default=1)
    trigger_type = models.CharField(
        max_length=24,
        choices=TriggerType.choices,
        default=TriggerType.MANUAL_ADMIN,
    )
    reason = models.TextField()
    escalated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="escalations_initiated",
    )
    escalated_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="escalations_received",
    )
    status = models.CharField(
        max_length=16,
        choices=EscalationStatus.choices,
        default=EscalationStatus.OPEN,
    )
    resolution_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"], name="idx_esc_status_created"),
            models.Index(fields=["complaint", "status"], name="idx_esc_cmp_status"),
        ]

    def __str__(self):
        return f"Escalation L{self.escalation_level} - {self.complaint.reference_number}"
