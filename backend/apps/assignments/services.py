from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import User, UserProfile
from apps.assignments.models import (
    ComplaintAssignment,
    ComplaintStatusHistory,
    Escalation,
)
from apps.audit.services import record_audit_log
from apps.complaints.models import Complaint
from apps.departments.services import resolve_sla_policy
from apps.notifications.models import Notification
from apps.notifications.services import create_notification

ALLOWED_TRANSITIONS = {
    Complaint.Status.SUBMITTED: {
        Complaint.Status.UNDER_REVIEW: {"DEPT_ADMIN", "PLATFORM_ADMIN"},
        Complaint.Status.ACCEPTED: {"DEPT_ADMIN", "PLATFORM_ADMIN"},
        Complaint.Status.REJECTED: {"DEPT_ADMIN", "PLATFORM_ADMIN"},
    },
    Complaint.Status.UNDER_REVIEW: {
        Complaint.Status.ACCEPTED: {"DEPT_ADMIN", "PLATFORM_ADMIN"},
        Complaint.Status.REJECTED: {"DEPT_ADMIN", "PLATFORM_ADMIN"},
    },
    Complaint.Status.ACCEPTED: {
        Complaint.Status.ASSIGNED: {"DEPT_ADMIN", "PLATFORM_ADMIN"},
        Complaint.Status.REJECTED: {"DEPT_ADMIN", "PLATFORM_ADMIN"},
    },
    Complaint.Status.ASSIGNED: {
        Complaint.Status.IN_PROGRESS: {"OFFICER", "DEPT_ADMIN", "PLATFORM_ADMIN"},
        Complaint.Status.ACCEPTED: {"OFFICER", "DEPT_ADMIN", "PLATFORM_ADMIN"},
    },
    Complaint.Status.IN_PROGRESS: {
        Complaint.Status.RESOLUTION_SUBMITTED: {"OFFICER", "DEPT_ADMIN", "PLATFORM_ADMIN"},
    },
    Complaint.Status.RESOLUTION_SUBMITTED: {
        Complaint.Status.RESOLVED: {"CITIZEN", "DEPT_ADMIN", "PLATFORM_ADMIN"},
        Complaint.Status.REOPENED: {"CITIZEN", "DEPT_ADMIN", "PLATFORM_ADMIN"},
    },
    Complaint.Status.RESOLVED: {
        Complaint.Status.REOPENED: {"CITIZEN", "DEPT_ADMIN", "PLATFORM_ADMIN"},
    },
    Complaint.Status.REOPENED: {
        Complaint.Status.ASSIGNED: {"DEPT_ADMIN", "PLATFORM_ADMIN"},
        Complaint.Status.IN_PROGRESS: {"OFFICER", "DEPT_ADMIN", "PLATFORM_ADMIN"},
        Complaint.Status.REJECTED: {"DEPT_ADMIN", "PLATFORM_ADMIN"},
    },
    Complaint.Status.REJECTED: {},
}

TERMINAL_OR_CLOSED_STATUSES = {
    Complaint.Status.RESOLVED,
    Complaint.Status.REJECTED,
}

STATUS_NOTIFICATION_MAP = {
    Complaint.Status.ACCEPTED: Notification.NotificationType.COMPLAINT_ACCEPTED,
    Complaint.Status.ASSIGNED: Notification.NotificationType.OFFICER_ASSIGNED,
    Complaint.Status.IN_PROGRESS: Notification.NotificationType.WORK_STARTED,
    Complaint.Status.RESOLUTION_SUBMITTED: Notification.NotificationType.EVIDENCE_SUBMITTED,
    Complaint.Status.RESOLVED: Notification.NotificationType.COMPLAINT_RESOLVED,
    Complaint.Status.REOPENED: Notification.NotificationType.COMPLAINT_REOPENED,
}


def verify_department_scope(user, complaint):
    """Ensure officers and department admins only act on complaints in their scope."""
    if user.role == User.Role.PLATFORM_ADMIN:
        return
    if user.role == User.Role.DEPT_ADMIN:
        managed_dept = getattr(getattr(user, "profile", None), "managed_department_id", None)
        if not managed_dept or complaint.department_id != managed_dept:
            raise PermissionDenied("You can only manage complaints in your own department.")
        return
    if user.role == User.Role.OFFICER:
        if complaint.current_officer_id != user.id:
            raise PermissionDenied("You can only update complaints currently assigned to you.")
        return
    if user.role == User.Role.CITIZEN:
        if complaint.reporter_id != user.id:
            raise PermissionDenied("Only the reporting citizen can perform this action.")


@transaction.atomic
def transition_complaint_status(
    *,
    complaint,
    target_status,
    actor,
    reason="",
    metadata=None,
    request=None,
):
    """Validate and execute a complaint status transition with immutable history & notifications."""
    complaint = Complaint.objects.select_for_update().get(pk=complaint.pk)
    current_status = complaint.status

    if target_status == current_status:
        raise ValidationError({"target_status": f"Complaint is already in {current_status} status."})

    allowed_targets = ALLOWED_TRANSITIONS.get(current_status, {})
    if target_status not in allowed_targets:
        raise ValidationError(
            {
                "target_status": (
                    f"Invalid transition from {current_status} to {target_status}."
                )
            }
        )

    allowed_roles = allowed_targets[target_status]
    if actor.role not in allowed_roles:
        raise PermissionDenied("Your role is not permitted to perform this status transition.")

    verify_department_scope(actor, complaint)

    clean_reason = (reason or "").strip()
    if target_status in (Complaint.Status.REJECTED, Complaint.Status.REOPENED) and not clean_reason:
        raise ValidationError(
            {"reason": f"A reason is required when moving a complaint to {target_status}."}
        )

    previous_status = complaint.status
    complaint.status = target_status
    now = timezone.now()

    if target_status == Complaint.Status.RESOLVED:
        complaint.resolved_at = now
        complaint.is_overdue = False
        ComplaintAssignment.objects.filter(complaint=complaint, is_active=True).update(
            status=ComplaintAssignment.AssignmentStatus.COMPLETED,
            completed_at=now,
            is_active=False,
        )
    elif target_status == Complaint.Status.REOPENED:
        complaint.resolved_at = None
        complaint.reopened_count += 1
        # Recalculate overdue flag if SLA has already passed
        if complaint.sla_due_at and complaint.sla_due_at < now:
            complaint.is_overdue = True

    complaint.save()

    ComplaintStatusHistory.objects.create(
        complaint=complaint,
        previous_status=previous_status,
        new_status=target_status,
        changed_by=actor,
        reason=clean_reason,
        metadata=metadata or {},
    )

    if target_status == Complaint.Status.REOPENED and complaint.reopened_count >= 2:
        create_escalation(
            complaint=complaint,
            trigger_type=Escalation.TriggerType.REOPEN_THRESHOLD,
            reason=f"Complaint reopened {complaint.reopened_count} times: {clean_reason}",
            escalated_by=actor,
            request=request,
        )

    notif_type = STATUS_NOTIFICATION_MAP.get(target_status, Notification.NotificationType.GENERAL)
    create_notification(
        recipient=complaint.reporter,
        complaint=complaint,
        notification_type=notif_type,
        title=f"{complaint.reference_number}: {target_status.replace('_', ' ').title()}",
        message=(
            f"Your complaint '{complaint.title}' moved from {previous_status} to {target_status}."
            + (f" Note: {clean_reason}" if clean_reason else "")
        ),
    )

    record_audit_log(
        actor=actor,
        action="COMPLAINT_STATUS_CHANGED",
        target_type="Complaint",
        target_id=complaint.id,
        summary=f"{complaint.reference_number}: {previous_status} -> {target_status}",
        metadata={"reason": clean_reason, **(metadata or {})},
        request=request,
    )
    return complaint


@transaction.atomic
def assign_officer_to_complaint(*, complaint, officer, assigned_by, notes="", request=None):
    """Assign or reassign a complaint to an active officer in the complaint's department."""
    complaint = Complaint.objects.select_for_update().get(pk=complaint.pk)
    verify_department_scope(assigned_by, complaint)

    if complaint.status in TERMINAL_OR_CLOSED_STATUSES:
        raise ValidationError("Cannot assign an officer to a resolved or rejected complaint.")

    if officer.role != User.Role.OFFICER or officer.account_status != User.AccountStatus.ACTIVE:
        raise ValidationError({"officer": "Target user must be an active department officer."})

    if not hasattr(officer, "officer_profile"):
        raise ValidationError({"officer": "Officer profile is missing for this user."})

    if officer.officer_profile.department_id != complaint.department_id:
        raise ValidationError(
            {"officer": "Officer must belong to the complaint's assigned department."}
        )

    # Mark any previous active assignment as reassigned
    ComplaintAssignment.objects.filter(complaint=complaint, is_active=True).update(
        status=ComplaintAssignment.AssignmentStatus.REASSIGNED,
        is_active=False,
    )

    assignment = ComplaintAssignment.objects.create(
        complaint=complaint,
        officer=officer,
        assigned_by=assigned_by,
        status=ComplaintAssignment.AssignmentStatus.PENDING_ACCEPTANCE,
        inspection_notes=(notes or "").strip(),
        is_active=True,
    )

    previous_status = complaint.status
    complaint.current_officer = officer
    if complaint.status in (
        Complaint.Status.SUBMITTED,
        Complaint.Status.UNDER_REVIEW,
        Complaint.Status.ACCEPTED,
        Complaint.Status.REOPENED,
    ):
        complaint.status = Complaint.Status.ASSIGNED
    complaint.save()

    ComplaintStatusHistory.objects.create(
        complaint=complaint,
        previous_status=previous_status,
        new_status=complaint.status,
        changed_by=assigned_by,
        reason=f"Assigned to officer {officer.full_name}" + (f" ({notes})" if notes else ""),
        metadata={"officer_id": officer.id, "assignment_id": assignment.id},
    )

    create_notification(
        recipient=officer,
        complaint=complaint,
        notification_type=Notification.NotificationType.OFFICER_ASSIGNED,
        title=f"New Assignment: {complaint.reference_number}",
        message=f"You have been assigned '{complaint.title}' in {complaint.locality}, {complaint.city}.",
    )
    create_notification(
        recipient=complaint.reporter,
        complaint=complaint,
        notification_type=Notification.NotificationType.OFFICER_ASSIGNED,
        title=f"Officer Assigned: {complaint.reference_number}",
        message=f"Field officer {officer.full_name} has been assigned to your complaint.",
    )

    record_audit_log(
        actor=assigned_by,
        action="COMPLAINT_ASSIGNED",
        target_type="Complaint",
        target_id=complaint.id,
        summary=f"Assigned {complaint.reference_number} to {officer.email}",
        metadata={"officer_id": officer.id, "assignment_id": assignment.id},
        request=request,
    )
    return assignment


@transaction.atomic
def create_escalation(
    *,
    complaint,
    trigger_type,
    reason,
    escalated_by=None,
    escalated_to=None,
    request=None,
):
    """Create a transparent escalation record and notify department admins."""
    last_level = (
        Escalation.objects.filter(complaint=complaint)
        .order_by("-escalation_level")
        .values_list("escalation_level", flat=True)
        .first()
        or 0
    )
    escalation = Escalation.objects.create(
        complaint=complaint,
        escalation_level=last_level + 1,
        trigger_type=trigger_type,
        reason=reason,
        escalated_by=escalated_by,
        escalated_to=escalated_to,
        status=Escalation.EscalationStatus.OPEN,
    )

    create_notification(
        recipient=complaint.reporter,
        complaint=complaint,
        notification_type=Notification.NotificationType.COMPLAINT_ESCALATED,
        title=f"Complaint Escalated (Level {escalation.escalation_level}): {complaint.reference_number}",
        message=f"Your complaint has been escalated for priority attention. Reason: {reason}",
    )

    dept_admins = User.objects.filter(
        role=User.Role.DEPT_ADMIN,
        account_status=User.AccountStatus.ACTIVE,
        profile__managed_department=complaint.department,
    )
    for admin_user in dept_admins:
        create_notification(
            recipient=admin_user,
            complaint=complaint,
            notification_type=Notification.NotificationType.COMPLAINT_ESCALATED,
            title=f"Escalation Alert L{escalation.escalation_level}: {complaint.reference_number}",
            message=reason,
        )

    record_audit_log(
        actor=escalated_by,
        action="COMPLAINT_ESCALATED",
        target_type="Escalation",
        target_id=escalation.id,
        summary=f"Escalated {complaint.reference_number} (L{escalation.escalation_level}, {trigger_type})",
        metadata={"complaint_id": complaint.id, "trigger_type": trigger_type},
        request=request,
    )
    return escalation


def sync_overdue_complaints():
    """
    Evaluate active complaints against their SLA deadlines, flag overdue ones,
    and trigger SLA_BREACH escalations / admin alerts when escalation window passes.
    """
    now = timezone.now()
    newly_overdue = Complaint.objects.filter(
        sla_due_at__lt=now,
        is_overdue=False,
    ).exclude(status__in=TERMINAL_OR_CLOSED_STATUSES).select_related("department", "reporter")

    flagged_count = 0
    for complaint in newly_overdue:
        complaint.is_overdue = True
        complaint.save(update_fields=["is_overdue", "updated_at"])
        flagged_count += 1

        dept_admins = User.objects.filter(
            role=User.Role.DEPT_ADMIN,
            account_status=User.AccountStatus.ACTIVE,
            profile__managed_department=complaint.department,
        )
        for admin_user in dept_admins:
            create_notification(
                recipient=admin_user,
                complaint=complaint,
                notification_type=Notification.NotificationType.SLA_OVERDUE,
                title=f"SLA Overdue: {complaint.reference_number}",
                message=f"Complaint '{complaint.title}' has breached its SLA deadline.",
            )

    # Check escalation threshold breaches for active overdue complaints without an SLA_BREACH escalation
    active_complaints = Complaint.objects.filter(is_overdue=True).exclude(
        status__in=TERMINAL_OR_CLOSED_STATUSES
    ).select_related("department", "category", "reporter")
    for complaint in active_complaints:
        _, escalation_hours = resolve_sla_policy(
            complaint.department, complaint.category, complaint.priority
        )
        if complaint.created_at + timedelta(hours=escalation_hours) <= now:
            already_escalated = Escalation.objects.filter(
                complaint=complaint,
                trigger_type=Escalation.TriggerType.SLA_BREACH,
            ).exists()
            if not already_escalated:
                create_escalation(
                    complaint=complaint,
                    trigger_type=Escalation.TriggerType.SLA_BREACH,
                    reason=(
                        f"Complaint exceeded {escalation_hours}h escalation threshold "
                        f"for {complaint.priority} priority."
                    ),
                )

    return flagged_count
