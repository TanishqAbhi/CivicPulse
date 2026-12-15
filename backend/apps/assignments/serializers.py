from rest_framework import serializers

from apps.accounts.models import User
from apps.assignments.models import ComplaintAssignment, Escalation
from apps.complaints.models import Complaint


class ComplaintAssignmentSerializer(serializers.ModelSerializer):
    complaint_reference = serializers.CharField(source="complaint.reference_number", read_only=True)
    complaint_title = serializers.CharField(source="complaint.title", read_only=True)
    complaint_status = serializers.CharField(source="complaint.status", read_only=True)
    complaint_priority = serializers.CharField(source="complaint.priority", read_only=True)
    complaint_city = serializers.CharField(source="complaint.city", read_only=True)
    complaint_locality = serializers.CharField(source="complaint.locality", read_only=True)
    complaint_sla_due_at = serializers.DateTimeField(source="complaint.sla_due_at", read_only=True)
    complaint_is_overdue = serializers.BooleanField(source="complaint.is_overdue", read_only=True)
    officer_name = serializers.CharField(source="officer.full_name", read_only=True)
    assigned_by_name = serializers.CharField(source="assigned_by.full_name", read_only=True)

    class Meta:
        model = ComplaintAssignment
        fields = [
            "id",
            "complaint",
            "complaint_reference",
            "complaint_title",
            "complaint_status",
            "complaint_priority",
            "complaint_city",
            "complaint_locality",
            "complaint_sla_due_at",
            "complaint_is_overdue",
            "officer",
            "officer_name",
            "assigned_by",
            "assigned_by_name",
            "status",
            "rejection_reason",
            "inspection_notes",
            "estimated_completion_date",
            "is_active",
            "assigned_at",
            "responded_at",
            "completed_at",
        ]


class AssignmentCreateSerializer(serializers.Serializer):
    complaint = serializers.PrimaryKeyRelatedField(queryset=Complaint.objects.all())
    officer = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=User.Role.OFFICER).select_related("officer_profile")
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class EscalationSerializer(serializers.ModelSerializer):
    complaint_reference = serializers.CharField(source="complaint.reference_number", read_only=True)
    complaint_title = serializers.CharField(source="complaint.title", read_only=True)
    department_name = serializers.CharField(source="complaint.department.name", read_only=True)
    escalated_by_name = serializers.CharField(
        source="escalated_by.full_name", read_only=True, default="System SLA Engine"
    )

    class Meta:
        model = Escalation
        fields = [
            "id",
            "complaint",
            "complaint_reference",
            "complaint_title",
            "department_name",
            "escalation_level",
            "trigger_type",
            "reason",
            "escalated_by_name",
            "status",
            "resolution_notes",
            "created_at",
            "resolved_at",
        ]
