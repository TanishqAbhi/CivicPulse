import os
import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone


def complaint_attachment_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    now = timezone.now()
    return f"complaints/{now:%Y/%m}/{instance.complaint_id}/{uuid.uuid4().hex}{ext}"


class ComplaintSequence(models.Model):
    """Atomic per-city, per-year sequence counter for unique reference numbers."""

    city_code = models.CharField(max_length=10)
    year = models.PositiveSmallIntegerField()
    last_sequence = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["city_code", "year"],
                name="uniq_complaint_seq_city_year",
            )
        ]

    def __str__(self):
        return f"{self.city_code}-{self.year}: {self.last_sequence}"


class Complaint(models.Model):
    """Core civic infrastructure complaint entity."""

    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        UNDER_REVIEW = "UNDER_REVIEW", "Under Review"
        ACCEPTED = "ACCEPTED", "Accepted"
        ASSIGNED = "ASSIGNED", "Assigned"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        RESOLUTION_SUBMITTED = "RESOLUTION_SUBMITTED", "Resolution Submitted"
        RESOLVED = "RESOLVED", "Resolved"
        REOPENED = "REOPENED", "Reopened"
        REJECTED = "REJECTED", "Rejected"

    class Priority(models.TextChoices):
        CRITICAL = "CRITICAL", "Critical"
        HIGH = "HIGH", "High"
        MEDIUM = "MEDIUM", "Medium"
        LOW = "LOW", "Low"

    reference_number = models.CharField(max_length=32, unique=True, db_index=True)
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reported_complaints",
    )
    category = models.ForeignKey(
        "departments.DepartmentCategory",
        on_delete=models.PROTECT,
        related_name="complaints",
    )
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.PROTECT,
        related_name="complaints",
    )
    current_officer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_complaints",
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    city = models.CharField(max_length=100, db_index=True)
    locality = models.CharField(max_length=150, db_index=True)
    address_description = models.CharField(max_length=300)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    priority = models.CharField(
        max_length=16,
        choices=Priority.choices,
        default=Priority.MEDIUM,
        db_index=True,
    )
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.SUBMITTED,
        db_index=True,
    )
    support_count = models.PositiveIntegerField(default=1)
    duplicate_override_reason = models.TextField(blank=True)
    related_complaint = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="related_duplicates",
    )
    sla_due_at = models.DateTimeField(null=True, blank=True, db_index=True)
    is_overdue = models.BooleanField(default=False, db_index=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    reopened_count = models.PositiveSmallIntegerField(default=0)
    is_public = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "priority"], name="idx_cmp_status_priority"),
            models.Index(fields=["department", "status"], name="idx_cmp_dept_status"),
            models.Index(fields=["category", "city"], name="idx_cmp_cat_city"),
            models.Index(fields=["city", "locality"], name="idx_cmp_city_locality"),
            models.Index(fields=["current_officer", "status"], name="idx_cmp_officer_status"),
            models.Index(fields=["latitude", "longitude"], name="idx_cmp_coords"),
        ]

    def __str__(self):
        return f"{self.reference_number} - {self.title}"


class ComplaintAttachment(models.Model):
    """Supporting evidence photographs uploaded by citizens or field officers."""

    class AttachmentType(models.TextChoices):
        INITIAL_EVIDENCE = "INITIAL_EVIDENCE", "Initial Evidence"
        BEFORE_WORK = "BEFORE_WORK", "Before Work"
        AFTER_WORK = "AFTER_WORK", "After Work"
        INSPECTION = "INSPECTION", "Inspection"

    complaint = models.ForeignKey(
        Complaint,
        on_delete=models.CASCADE,
        related_name="attachments",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="uploaded_attachments",
    )
    attachment_type = models.CharField(
        max_length=20,
        choices=AttachmentType.choices,
        default=AttachmentType.INITIAL_EVIDENCE,
    )
    file = models.ImageField(upload_to=complaint_attachment_upload_path)
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=80)
    file_size_bytes = models.PositiveIntegerField()
    caption = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["complaint", "attachment_type"], name="idx_attach_cmp_type"),
        ]

    def __str__(self):
        return f"{self.complaint.reference_number} ({self.attachment_type})"


class ComplaintComment(models.Model):
    """Citizen comments and staff internal work notes on a complaint."""

    complaint = models.ForeignKey(
        Complaint,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="complaint_comments",
    )
    body = models.TextField()
    is_internal_note = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["complaint", "is_internal_note", "created_at"], name="idx_comment_cmp_internal"),
        ]

    def __str__(self):
        return f"Comment by {self.author_id} on {self.complaint.reference_number}"


class ComplaintSupport(models.Model):
    """Tracks unique citizen followers/supporters on an existing complaint."""

    complaint = models.ForeignKey(
        Complaint,
        on_delete=models.CASCADE,
        related_name="supports",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="supported_complaints",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["complaint", "user"],
                name="uniq_complaint_support_user",
            )
        ]

    def __str__(self):
        return f"{self.user_id} supports {self.complaint.reference_number}"
