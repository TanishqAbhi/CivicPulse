from django.db import transaction
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.assignments.models import (
    ComplaintAssignment,
    ComplaintStatusHistory,
    Escalation,
)
from apps.assignments.serializers import (
    AssignmentCreateSerializer,
    ComplaintAssignmentSerializer,
    EscalationSerializer,
)
from apps.assignments.services import (
    assign_officer_to_complaint,
    sync_overdue_complaints,
    transition_complaint_status,
)
from apps.audit.services import record_audit_log
from apps.common.permissions import IsActiveAccount, IsDeptOrPlatformAdmin
from apps.complaints.models import Complaint
from apps.notifications.models import Notification
from apps.notifications.services import create_notification


class AssignmentListCreateView(generics.ListCreateAPIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsDeptOrPlatformAdmin()]
        return [IsActiveAccount()]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return AssignmentCreateSerializer
        return ComplaintAssignmentSerializer

    def get_queryset(self):
        user = self.request.user
        qs = ComplaintAssignment.objects.select_related(
            "complaint",
            "complaint__department",
            "officer",
            "assigned_by",
        ).order_by("-assigned_at")

        if user.role == User.Role.OFFICER:
            qs = qs.filter(officer=user)
        elif user.role == User.Role.DEPT_ADMIN:
            managed_dept = getattr(getattr(user, "profile", None), "managed_department_id", None)
            if not managed_dept:
                return qs.none()
            qs = qs.filter(complaint__department_id=managed_dept)
        elif user.role == User.Role.CITIZEN:
            qs = qs.filter(complaint__reporter=user)

        active_param = self.request.query_params.get("is_active")
        if active_param in ("true", "false"):
            qs = qs.filter(is_active=(active_param == "true"))

        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)

        return qs

    def create(self, request, *args, **kwargs):
        serializer = AssignmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment = assign_officer_to_complaint(
            complaint=serializer.validated_data["complaint"],
            officer=serializer.validated_data["officer"],
            assigned_by=request.user,
            notes=serializer.validated_data.get("notes", ""),
            request=request,
        )
        return Response(
            ComplaintAssignmentSerializer(assignment).data,
            status=status.HTTP_201_CREATED,
        )


class AssignmentDetailView(APIView):
    permission_classes = [IsActiveAccount]

    @transaction.atomic
    def patch(self, request, pk):
        try:
            assignment = (
                ComplaintAssignment.objects.select_for_update()
                .select_related("complaint", "complaint__department", "officer")
                .get(pk=pk)
            )
        except ComplaintAssignment.DoesNotExist:
            return Response({"detail": "Assignment not found."}, status=status.HTTP_404_NOT_FOUND)

        user = request.user
        is_assigned_officer = user.role == User.Role.OFFICER and assignment.officer_id == user.id
        is_admin = user.role == User.Role.PLATFORM_ADMIN or (
            user.role == User.Role.DEPT_ADMIN
            and getattr(getattr(user, "profile", None), "managed_department_id", None)
            == assignment.complaint.department_id
        )

        if not (is_assigned_officer or is_admin):
            raise PermissionDenied("You do not have permission to update this assignment.")

        action = request.data.get("action")
        now = timezone.now()

        if action == "ACCEPT":
            if assignment.status != ComplaintAssignment.AssignmentStatus.PENDING_ACCEPTANCE:
                raise ValidationError("Only pending assignments can be accepted.")
            assignment.status = ComplaintAssignment.AssignmentStatus.ACCEPTED
            assignment.responded_at = now
            if "estimated_completion_date" in request.data and request.data["estimated_completion_date"]:
                assignment.estimated_completion_date = request.data["estimated_completion_date"]
            if "inspection_notes" in request.data:
                assignment.inspection_notes = request.data["inspection_notes"].strip()
            assignment.save()

            record_audit_log(
                actor=user,
                action="ASSIGNMENT_ACCEPTED",
                target_type="ComplaintAssignment",
                target_id=assignment.id,
                summary=f"Officer {assignment.officer.email} accepted {assignment.complaint.reference_number}",
                request=request,
            )

        elif action == "REJECT":
            if assignment.status not in (
                ComplaintAssignment.AssignmentStatus.PENDING_ACCEPTANCE,
                ComplaintAssignment.AssignmentStatus.ACCEPTED,
            ):
                raise ValidationError("This assignment can no longer be rejected.")
            reason = (request.data.get("rejection_reason") or "").strip()
            if not reason:
                raise ValidationError({"rejection_reason": "A reason is required to reject an assignment."})

            assignment.status = ComplaintAssignment.AssignmentStatus.REJECTED
            assignment.rejection_reason = reason
            assignment.responded_at = now
            assignment.is_active = False
            assignment.save()

            complaint = assignment.complaint
            prev_status = complaint.status
            complaint.current_officer = None
            complaint.status = Complaint.Status.ACCEPTED
            complaint.save(update_fields=["current_officer", "status", "updated_at"])

            ComplaintStatusHistory.objects.create(
                complaint=complaint,
                previous_status=prev_status,
                new_status=Complaint.Status.ACCEPTED,
                changed_by=user,
                reason=f"Officer rejected assignment: {reason}",
                metadata={"assignment_id": assignment.id},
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
                    notification_type=Notification.NotificationType.GENERAL,
                    title=f"Assignment Rejected: {complaint.reference_number}",
                    message=f"{assignment.officer.full_name} rejected assignment. Reason: {reason}",
                )

            record_audit_log(
                actor=user,
                action="ASSIGNMENT_REJECTED",
                target_type="ComplaintAssignment",
                target_id=assignment.id,
                summary=f"Officer {assignment.officer.email} rejected {complaint.reference_number}",
                metadata={"reason": reason},
                request=request,
            )

        elif action == "START_WORK":
            if assignment.status == ComplaintAssignment.AssignmentStatus.PENDING_ACCEPTANCE:
                assignment.status = ComplaintAssignment.AssignmentStatus.ACCEPTED
                assignment.responded_at = now
            if "inspection_notes" in request.data:
                assignment.inspection_notes = request.data["inspection_notes"].strip()
            if "estimated_completion_date" in request.data and request.data["estimated_completion_date"]:
                assignment.estimated_completion_date = request.data["estimated_completion_date"]
            assignment.save()
            transition_complaint_status(
                complaint=assignment.complaint,
                target_status=Complaint.Status.IN_PROGRESS,
                actor=user,
                reason=assignment.inspection_notes or "Field work started by officer.",
                request=request,
            )

        elif action == "SUBMIT_RESOLUTION":
            if "inspection_notes" in request.data:
                assignment.inspection_notes = request.data["inspection_notes"].strip()
            assignment.save()
            transition_complaint_status(
                complaint=assignment.complaint,
                target_status=Complaint.Status.RESOLUTION_SUBMITTED,
                actor=user,
                reason=request.data.get("reason") or assignment.inspection_notes or "Work completed and submitted for verification.",
                request=request,
            )

        else:
            # Update inspection notes or estimated completion date without status action
            updated_fields = []
            if "inspection_notes" in request.data:
                assignment.inspection_notes = (request.data["inspection_notes"] or "").strip()
                updated_fields.append("inspection_notes")
            if "estimated_completion_date" in request.data:
                assignment.estimated_completion_date = request.data["estimated_completion_date"] or None
                updated_fields.append("estimated_completion_date")
            if updated_fields:
                assignment.save(update_fields=updated_fields)

        assignment.refresh_from_db()
        return Response(ComplaintAssignmentSerializer(assignment).data)


class EscalationListView(generics.ListAPIView):
    serializer_class = EscalationSerializer
    permission_classes = [IsDeptOrPlatformAdmin]

    def get_queryset(self):
        # Evaluate SLA overdue states before returning escalations
        sync_overdue_complaints()
        qs = Escalation.objects.select_related(
            "complaint", "complaint__department", "escalated_by"
        ).order_by("-created_at")

        if self.request.user.role == User.Role.DEPT_ADMIN:
            managed_dept = getattr(getattr(self.request.user, "profile", None), "managed_department_id", None)
            if not managed_dept:
                return qs.none()
            qs = qs.filter(complaint__department_id=managed_dept)

        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        return qs


class EscalationDetailView(APIView):
    permission_classes = [IsDeptOrPlatformAdmin]

    def patch(self, request, pk):
        try:
            escalation = Escalation.objects.select_related("complaint").get(pk=pk)
        except Escalation.DoesNotExist:
            return Response({"detail": "Escalation not found."}, status=status.HTTP_404_NOT_FOUND)

        if request.user.role == User.Role.DEPT_ADMIN:
            managed_dept = getattr(getattr(request.user, "profile", None), "managed_department_id", None)
            if escalation.complaint.department_id != managed_dept:
                raise PermissionDenied("You can only manage escalations for your department.")

        new_status = request.data.get("status")
        if new_status not in Escalation.EscalationStatus.values:
            raise ValidationError({"status": "Invalid escalation status."})

        escalation.status = new_status
        if "resolution_notes" in request.data:
            escalation.resolution_notes = (request.data["resolution_notes"] or "").strip()
        if new_status == Escalation.EscalationStatus.RESOLVED:
            escalation.resolved_at = timezone.now()
        escalation.save()

        record_audit_log(
            actor=request.user,
            action="ESCALATION_UPDATED",
            target_type="Escalation",
            target_id=escalation.id,
            summary=f"Escalation #{escalation.id} marked {new_status}",
            request=request,
        )
        return Response(EscalationSerializer(escalation).data)
