from django.utils import timezone
from rest_framework import generics, serializers, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import AuditLog, MisuseReport
from apps.audit.services import record_audit_log
from apps.common.permissions import IsPlatformAdmin


class AuditLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.CharField(source="actor.email", read_only=True, default="System")
    actor_role = serializers.CharField(source="actor.role", read_only=True, default="SYSTEM")

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "actor_email",
            "actor_role",
            "action",
            "target_type",
            "target_id",
            "summary",
            "metadata",
            "ip_address",
            "created_at",
        ]


class MisuseReportSerializer(serializers.ModelSerializer):
    complaint_reference = serializers.CharField(source="complaint.reference_number", read_only=True)
    complaint_title = serializers.CharField(source="complaint.title", read_only=True)
    reported_by_email = serializers.CharField(source="reported_by.email", read_only=True)
    reviewed_by_email = serializers.CharField(
        source="reviewed_by.email", read_only=True, default=None
    )

    class Meta:
        model = MisuseReport
        fields = [
            "id",
            "complaint",
            "complaint_reference",
            "complaint_title",
            "reported_by_email",
            "reason",
            "details",
            "status",
            "reviewed_by_email",
            "review_notes",
            "created_at",
            "reviewed_at",
        ]


class AuditLogListView(generics.ListAPIView):
    serializer_class = AuditLogSerializer
    permission_classes = [IsPlatformAdmin]
    filterset_fields = ["action", "target_type"]
    search_fields = ["summary", "target_id", "actor__email"]

    def get_queryset(self):
        return AuditLog.objects.select_related("actor").order_by("-created_at")


class MisuseReportListView(generics.ListAPIView):
    serializer_class = MisuseReportSerializer
    permission_classes = [IsPlatformAdmin]
    filterset_fields = ["status"]

    def get_queryset(self):
        return MisuseReport.objects.select_related(
            "complaint", "reported_by", "reviewed_by"
        ).order_by("-created_at")


class MisuseReportDetailView(APIView):
    permission_classes = [IsPlatformAdmin]

    def patch(self, request, pk):
        try:
            report = MisuseReport.objects.select_related("complaint").get(pk=pk)
        except MisuseReport.DoesNotExist:
            return Response({"detail": "Misuse report not found."}, status=status.HTTP_404_NOT_FOUND)

        new_status = request.data.get("status")
        if new_status not in (
            MisuseReport.ReportStatus.VALIDATED,
            MisuseReport.ReportStatus.DISMISSED,
        ):
            raise ValidationError({"status": "Status must be VALIDATED or DISMISSED."})

        report.status = new_status
        report.reviewed_by = request.user
        report.review_notes = (request.data.get("review_notes") or "").strip()
        report.reviewed_at = timezone.now()
        report.save()

        hide_complaint = bool(request.data.get("hide_complaint", False))
        if new_status == MisuseReport.ReportStatus.VALIDATED and hide_complaint:
            report.complaint.is_public = False
            report.complaint.save(update_fields=["is_public", "updated_at"])

        record_audit_log(
            actor=request.user,
            action="MISUSE_REVIEWED",
            target_type="MisuseReport",
            target_id=report.id,
            summary=f"Misuse report #{report.id} marked {new_status}",
            metadata={"hide_complaint": hide_complaint},
            request=request,
        )
        return Response(MisuseReportSerializer(report).data)
