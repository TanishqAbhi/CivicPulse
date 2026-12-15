from django.db import transaction
from django.db.models import F, Q
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.assignments.models import ComplaintStatusHistory
from apps.assignments.services import create_escalation, transition_complaint_status
from apps.audit.models import MisuseReport
from apps.audit.services import record_audit_log
from apps.common.permissions import IsActiveAccount
from apps.complaints.filters import ComplaintFilter
from apps.complaints.models import (
    Complaint,
    ComplaintAttachment,
    ComplaintComment,
    ComplaintSupport,
)
from apps.complaints.serializers import (
    ComplaintAttachmentSerializer,
    ComplaintCommentSerializer,
    ComplaintCreateSerializer,
    ComplaintDetailSerializer,
    ComplaintListSerializer,
    DuplicateCheckSerializer,
)
from apps.complaints.services import (
    find_potential_duplicates,
    haversine_km,
    validate_image_file,
)


class ComplaintListCreateView(generics.ListCreateAPIView):
    filterset_class = ComplaintFilter
    search_fields = ["reference_number", "title", "description", "locality", "city"]
    ordering_fields = ["created_at", "support_count", "priority", "sla_due_at"]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsActiveAccount()]

    def get_throttles(self):
        if self.request.method == "POST":
            self.throttle_scope = "complaint_create"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    def get_queryset(self):
        qs = (
            Complaint.objects.filter(is_public=True)
            .select_related("category", "department", "current_officer", "reporter")
            .order_by("-created_at")
        )
        user = self.request.user
        params = self.request.query_params

        if params.get("mine") == "true" and user.is_authenticated:
            qs = qs.filter(reporter=user)
        elif params.get("followed") == "true" and user.is_authenticated:
            qs = qs.filter(supports__user=user)
        elif params.get("assigned_to_me") == "true" and user.is_authenticated:
            qs = qs.filter(current_officer=user)
        elif (
            params.get("my_department") == "true"
            and user.is_authenticated
            and user.role == User.Role.DEPT_ADMIN
        ):
            managed_dept = getattr(getattr(user, "profile", None), "managed_department_id", None)
            if managed_dept:
                qs = qs.filter(department_id=managed_dept)
            else:
                qs = qs.none()

        # Optional open/resolved shorthand filter
        bucket = params.get("bucket")
        if bucket == "open":
            qs = qs.exclude(status__in=[Complaint.Status.RESOLVED, Complaint.Status.REJECTED])
        elif bucket == "resolved":
            qs = qs.filter(status=Complaint.Status.RESOLVED)

        return qs

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())

        # Optional bounding/radial geographic discovery (?lat=..&lng=..&radius_km=5)
        lat = request.query_params.get("lat")
        lng = request.query_params.get("lng")
        radius_km = request.query_params.get("radius_km")
        if lat and lng and radius_km:
            try:
                lat_f = float(lat)
                lng_f = float(lng)
                rad_f = float(radius_km)
                delta_deg = rad_f / 111.0
                candidates = queryset.filter(
                    latitude__isnull=False,
                    longitude__isnull=False,
                    latitude__range=(lat_f - delta_deg, lat_f + delta_deg),
                    longitude__range=(lng_f - delta_deg, lng_f + delta_deg),
                )
                matching_ids = [
                    c.id
                    for c in candidates
                    if haversine_km(lat_f, lng_f, c.latitude, c.longitude) <= rad_f
                ]
                queryset = queryset.filter(id__in=matching_ids)
            except ValueError:
                pass

        page = self.paginate_queryset(queryset)
        items = page if page is not None else queryset

        supported_ids = set()
        if request.user.is_authenticated and items:
            ids = [c.id for c in items]
            supported_ids = set(
                ComplaintSupport.objects.filter(
                    user_id=request.user.id, complaint_id__in=ids
                ).values_list("complaint_id", flat=True)
            )

        serializer = ComplaintListSerializer(
            items,
            many=True,
            context={"request": request, "supported_complaint_ids": supported_ids},
        )
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response({"results": serializer.data})

    def create(self, request, *args, **kwargs):
        serializer = ComplaintCreateSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        complaint = serializer.save()
        detail = ComplaintDetailSerializer(complaint, context={"request": request})
        return Response(detail.data, status=status.HTTP_201_CREATED)


class DuplicateCheckView(APIView):
    permission_classes = [IsActiveAccount]

    def post(self, request):
        serializer = DuplicateCheckSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        matches = find_potential_duplicates(
            category_id=data["category"],
            city=data["city"],
            locality=data["locality"],
            title=data["title"],
            latitude=data.get("latitude"),
            longitude=data.get("longitude"),
        )
        return Response({"matches": matches, "count": len(matches)})


class ComplaintDetailView(generics.RetrieveUpdateAPIView):
    queryset = Complaint.objects.select_related(
        "category", "department", "current_officer", "reporter"
    ).prefetch_related("attachments__uploaded_by")

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsActiveAccount()]

    def retrieve(self, request, *args, **kwargs):
        complaint = self.get_object()
        serializer = ComplaintDetailSerializer(complaint, context={"request": request})
        return Response(serializer.data)

    def patch(self, request, *args, **kwargs):
        complaint = self.get_object()
        user = request.user
        is_owner = complaint.reporter_id == user.id
        is_admin = user.role in (User.Role.DEPT_ADMIN, User.Role.PLATFORM_ADMIN)

        if not (is_owner or is_admin):
            raise PermissionDenied("You do not have permission to edit this complaint.")

        if is_owner and not is_admin and complaint.status not in (
            Complaint.Status.SUBMITTED,
            Complaint.Status.UNDER_REVIEW,
        ):
            raise ValidationError("Complaints can only be edited before departmental acceptance.")

        editable_fields = {"title", "description", "address_description"}
        if is_admin:
            editable_fields.add("priority")

        updated_fields = []
        for field in editable_fields:
            if field in request.data:
                setattr(complaint, field, request.data[field])
                updated_fields.append(field)

        if updated_fields:
            complaint.save(update_fields=updated_fields + ["updated_at"])
            record_audit_log(
                actor=user,
                action="COMPLAINT_UPDATED",
                target_type="Complaint",
                target_id=complaint.id,
                summary=f"Updated fields {updated_fields} on {complaint.reference_number}",
                request=request,
            )
        return Response(ComplaintDetailSerializer(complaint, context={"request": request}).data)


class ComplaintAttachmentUploadView(APIView):
    permission_classes = [IsActiveAccount]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        try:
            complaint = Complaint.objects.get(pk=pk)
        except Complaint.DoesNotExist:
            return Response({"detail": "Complaint not found."}, status=status.HTTP_404_NOT_FOUND)

        user = request.user
        attachment_type = request.data.get(
            "attachment_type", ComplaintAttachment.AttachmentType.INITIAL_EVIDENCE
        )

        if attachment_type not in ComplaintAttachment.AttachmentType.values:
            raise ValidationError({"attachment_type": "Invalid attachment type."})

        is_reporter = complaint.reporter_id == user.id
        is_assigned_officer = (
            user.role == User.Role.OFFICER and complaint.current_officer_id == user.id
        )
        is_admin = user.role == User.Role.PLATFORM_ADMIN or (
            user.role == User.Role.DEPT_ADMIN
            and getattr(getattr(user, "profile", None), "managed_department_id", None)
            == complaint.department_id
        )

        if attachment_type == ComplaintAttachment.AttachmentType.INITIAL_EVIDENCE:
            if not (is_reporter or is_admin):
                raise PermissionDenied("Only the reporter or admin can add initial evidence.")
        else:
            if not (is_assigned_officer or is_admin):
                raise PermissionDenied(
                    "Only the assigned officer or department admin can upload inspection/work evidence."
                )

        files = request.FILES.getlist("files") or (
            [request.FILES["file"]] if "file" in request.FILES else []
        )
        if not files:
            raise ValidationError({"file": "Please select at least one image to upload."})

        created = []
        caption = (request.data.get("caption") or "").strip()[:255]
        for uploaded_file in files[:5]:
            validate_image_file(uploaded_file)
            att = ComplaintAttachment.objects.create(
                complaint=complaint,
                uploaded_by=user,
                attachment_type=attachment_type,
                file=uploaded_file,
                original_filename=uploaded_file.name[:255],
                content_type=getattr(uploaded_file, "content_type", "image/jpeg")[:80],
                file_size_bytes=uploaded_file.size,
                caption=caption,
            )
            created.append(att)

        return Response(
            ComplaintAttachmentSerializer(created, many=True, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class ComplaintSupportToggleView(APIView):
    permission_classes = [IsActiveAccount]

    @transaction.atomic
    def post(self, request, pk):
        try:
            complaint = Complaint.objects.select_for_update().get(pk=pk)
        except Complaint.DoesNotExist:
            return Response({"detail": "Complaint not found."}, status=status.HTTP_404_NOT_FOUND)

        existing = ComplaintSupport.objects.filter(complaint=complaint, user=request.user).first()
        if existing:
            if complaint.reporter_id == request.user.id:
                raise ValidationError("You are the primary reporter of this complaint.")
            existing.delete()
            complaint.support_count = max(1, complaint.support_count - 1)
            supported = False
        else:
            ComplaintSupport.objects.create(complaint=complaint, user=request.user)
            complaint.support_count = F("support_count") + 1
            supported = True

        complaint.save(update_fields=["support_count", "updated_at"])
        complaint.refresh_from_db(fields=["support_count"])
        return Response({"supported": supported, "support_count": complaint.support_count})


class ComplaintCommentListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsActiveAccount()]

    def get(self, request, pk):
        try:
            complaint = Complaint.objects.get(pk=pk)
        except Complaint.DoesNotExist:
            return Response({"detail": "Complaint not found."}, status=status.HTTP_404_NOT_FOUND)

        is_staff_role = bool(
            request.user.is_authenticated
            and request.user.role in (User.Role.OFFICER, User.Role.DEPT_ADMIN, User.Role.PLATFORM_ADMIN)
        )
        qs = complaint.comments.select_related("author")
        if not is_staff_role:
            qs = qs.filter(is_internal_note=False)
        return Response({"results": ComplaintCommentSerializer(qs, many=True).data})

    def post(self, request, pk):
        try:
            complaint = Complaint.objects.get(pk=pk)
        except Complaint.DoesNotExist:
            return Response({"detail": "Complaint not found."}, status=status.HTTP_404_NOT_FOUND)

        body = (request.data.get("body") or "").strip()
        if not body:
            raise ValidationError({"body": "Comment text cannot be empty."})

        is_internal = bool(request.data.get("is_internal_note", False))
        is_staff_role = request.user.role in (
            User.Role.OFFICER,
            User.Role.DEPT_ADMIN,
            User.Role.PLATFORM_ADMIN,
        )
        if is_internal and not is_staff_role:
            raise PermissionDenied("Only officers and administrators can post internal work notes.")

        if not is_internal and request.user.role == User.Role.CITIZEN:
            # Citizens can comment on complaints they reported or follow
            is_follower = ComplaintSupport.objects.filter(
                complaint=complaint, user=request.user
            ).exists()
            if complaint.reporter_id != request.user.id and not is_follower:
                raise PermissionDenied("Follow or own this complaint to add public comments.")

        comment = ComplaintComment.objects.create(
            complaint=complaint,
            author=request.user,
            body=body,
            is_internal_note=is_internal,
        )
        return Response(
            ComplaintCommentSerializer(comment).data,
            status=status.HTTP_201_CREATED,
        )


class ComplaintHistoryView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        try:
            complaint = Complaint.objects.get(pk=pk)
        except Complaint.DoesNotExist:
            return Response({"detail": "Complaint not found."}, status=status.HTTP_404_NOT_FOUND)

        history = (
            ComplaintStatusHistory.objects.filter(complaint=complaint)
            .select_related("changed_by")
            .order_by("created_at")
        )
        results = [
            {
                "id": item.id,
                "previous_status": item.previous_status,
                "new_status": item.new_status,
                "changed_by_name": item.changed_by.full_name,
                "changed_by_role": item.changed_by.role,
                "reason": item.reason,
                "created_at": item.created_at,
            }
            for item in history
        ]
        return Response({"results": results})


class ComplaintTransitionView(APIView):
    permission_classes = [IsActiveAccount]

    def post(self, request, pk):
        try:
            complaint = Complaint.objects.get(pk=pk)
        except Complaint.DoesNotExist:
            return Response({"detail": "Complaint not found."}, status=status.HTTP_404_NOT_FOUND)

        target_status = request.data.get("target_status")
        if not target_status:
            raise ValidationError({"target_status": "target_status is required."})

        updated = transition_complaint_status(
            complaint=complaint,
            target_status=target_status,
            actor=request.user,
            reason=request.data.get("reason", ""),
            request=request,
        )
        return Response(ComplaintDetailSerializer(updated, context={"request": request}).data)


class ComplaintEscalateView(APIView):
    permission_classes = [IsActiveAccount]

    def post(self, request, pk):
        try:
            complaint = Complaint.objects.get(pk=pk)
        except Complaint.DoesNotExist:
            return Response({"detail": "Complaint not found."}, status=status.HTTP_404_NOT_FOUND)

        user = request.user
        is_allowed = (
            user.role in (User.Role.DEPT_ADMIN, User.Role.PLATFORM_ADMIN)
            or (complaint.reporter_id == user.id and complaint.is_overdue)
        )
        if not is_allowed:
            raise PermissionDenied(
                "Only administrators or citizens with an overdue complaint can trigger escalation."
            )

        reason = (request.data.get("reason") or "").strip()
        if not reason:
            raise ValidationError({"reason": "Please provide an escalation reason."})

        esc = create_escalation(
            complaint=complaint,
            trigger_type="MANUAL_ADMIN" if user.role != User.Role.CITIZEN else "SLA_BREACH",
            reason=reason,
            escalated_by=user,
            request=request,
        )
        return Response(
            {
                "id": esc.id,
                "escalation_level": esc.escalation_level,
                "status": esc.status,
                "reason": esc.reason,
                "created_at": esc.created_at,
            },
            status=status.HTTP_201_CREATED,
        )


class ComplaintMisuseReportView(APIView):
    permission_classes = [IsActiveAccount]

    def post(self, request, pk):
        try:
            complaint = Complaint.objects.get(pk=pk)
        except Complaint.DoesNotExist:
            return Response({"detail": "Complaint not found."}, status=status.HTTP_404_NOT_FOUND)

        reason = (request.data.get("reason") or "").strip()
        if not reason:
            raise ValidationError({"reason": "Please provide a reason for reporting misuse."})

        report = MisuseReport.objects.create(
            complaint=complaint,
            reported_by=request.user,
            reason=reason[:120],
            details=(request.data.get("details") or "").strip(),
        )
        record_audit_log(
            actor=request.user,
            action="MISUSE_REPORTED",
            target_type="MisuseReport",
            target_id=report.id,
            summary=f"Misuse reported on {complaint.reference_number}: {reason[:80]}",
            request=request,
        )
        return Response(
            {"id": report.id, "status": report.status, "detail": "Misuse report submitted."},
            status=status.HTTP_201_CREATED,
        )
