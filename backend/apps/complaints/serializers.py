from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import User
from apps.assignments.models import ComplaintAssignment, ComplaintStatusHistory
from apps.audit.services import record_audit_log
from apps.complaints.models import (
    Complaint,
    ComplaintAttachment,
    ComplaintComment,
    ComplaintSupport,
)
from apps.complaints.services import generate_complaint_reference, validate_image_file
from apps.departments.models import DepartmentCategory
from apps.departments.services import calculate_sla_deadline
from apps.notifications.models import Notification
from apps.notifications.services import create_notification


class ComplaintAttachmentSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()
    uploaded_by_name = serializers.CharField(source="uploaded_by.full_name", read_only=True)

    class Meta:
        model = ComplaintAttachment
        fields = [
            "id",
            "attachment_type",
            "file_url",
            "original_filename",
            "content_type",
            "file_size_bytes",
            "caption",
            "uploaded_by_name",
            "created_at",
        ]

    def get_file_url(self, obj):
        request = self.context.get("request")
        if not obj.file:
            return None
        return request.build_absolute_uri(obj.file.url) if request else obj.file.url


class ComplaintCommentSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.full_name", read_only=True)
    author_role = serializers.CharField(source="author.role", read_only=True)

    class Meta:
        model = ComplaintComment
        fields = [
            "id",
            "author",
            "author_name",
            "author_role",
            "body",
            "is_internal_note",
            "created_at",
        ]
        read_only_fields = ["id", "author", "author_name", "author_role", "created_at"]


class ComplaintListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    current_officer_name = serializers.CharField(
        source="current_officer.full_name", read_only=True, default=None
    )
    has_supported = serializers.SerializerMethodField()

    class Meta:
        model = Complaint
        fields = [
            "id",
            "reference_number",
            "title",
            "category",
            "category_name",
            "department",
            "department_name",
            "current_officer",
            "current_officer_name",
            "city",
            "locality",
            "priority",
            "status",
            "support_count",
            "has_supported",
            "latitude",
            "longitude",
            "sla_due_at",
            "is_overdue",
            "reopened_count",
            "created_at",
            "updated_at",
        ]

    def get_has_supported(self, obj):
        supported_ids = self.context.get("supported_complaint_ids")
        if supported_ids is not None:
            return obj.id in supported_ids
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return obj.supports.filter(user_id=request.user.id).exists()


class ComplaintDetailSerializer(ComplaintListSerializer):
    attachments = ComplaintAttachmentSerializer(many=True, read_only=True)
    comments = serializers.SerializerMethodField()
    reporter_name = serializers.SerializerMethodField()
    is_reporter = serializers.SerializerMethodField()
    active_assignment = serializers.SerializerMethodField()

    class Meta(ComplaintListSerializer.Meta):
        fields = ComplaintListSerializer.Meta.fields + [
            "description",
            "address_description",
            "duplicate_override_reason",
            "related_complaint",
            "resolved_at",
            "reporter_name",
            "is_reporter",
            "attachments",
            "comments",
            "active_assignment",
        ]

    def get_reporter_name(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return "Verified Citizen"
        if (
            request.user.id == obj.reporter_id
            or request.user.role in (User.Role.OFFICER, User.Role.DEPT_ADMIN, User.Role.PLATFORM_ADMIN)
        ):
            return obj.reporter.full_name
        return "Verified Citizen"

    def get_is_reporter(self, obj):
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and request.user.id == obj.reporter_id)

    def get_comments(self, obj):
        request = self.context.get("request")
        is_staff_role = bool(
            request
            and request.user.is_authenticated
            and request.user.role in (User.Role.OFFICER, User.Role.DEPT_ADMIN, User.Role.PLATFORM_ADMIN)
        )
        qs = obj.comments.select_related("author")
        if not is_staff_role:
            qs = qs.filter(is_internal_note=False)
        return ComplaintCommentSerializer(qs, many=True).data

    def get_active_assignment(self, obj):
        assignment = (
            obj.assignments.filter(is_active=True)
            .select_related("officer", "assigned_by")
            .first()
        )
        if not assignment:
            return None
        return {
            "id": assignment.id,
            "officer_id": assignment.officer_id,
            "officer_name": assignment.officer.full_name,
            "status": assignment.status,
            "inspection_notes": assignment.inspection_notes,
            "estimated_completion_date": assignment.estimated_completion_date,
            "assigned_at": assignment.assigned_at,
            "responded_at": assignment.responded_at,
        }


class ComplaintCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(min_length=15)
    category = serializers.PrimaryKeyRelatedField(
        queryset=DepartmentCategory.objects.filter(is_active=True).select_related("default_department")
    )
    city = serializers.CharField(max_length=100)
    locality = serializers.CharField(max_length=150)
    address_description = serializers.CharField(max_length=300)
    latitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True
    )
    longitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True
    )
    priority = serializers.ChoiceField(
        choices=Complaint.Priority.choices, default=Complaint.Priority.MEDIUM
    )
    related_complaint = serializers.PrimaryKeyRelatedField(
        queryset=Complaint.objects.all(), required=False, allow_null=True
    )
    duplicate_override_reason = serializers.CharField(required=False, allow_blank=True)

    def validate_latitude(self, value):
        if value is not None and not (-90 <= float(value) <= 90):
            raise serializers.ValidationError("Latitude must be between -90 and 90.")
        return value

    def validate_longitude(self, value):
        if value is not None and not (-180 <= float(value) <= 180):
            raise serializers.ValidationError("Longitude must be between -180 and 180.")
        return value

    def validate(self, attrs):
        request = self.context["request"]
        user = request.user
        title = attrs["title"].strip()
        city = attrs["city"].strip()
        locality = attrs["locality"].strip()
        category = attrs["category"]

        # Guard against rapid double-click duplicate submissions within 60 seconds
        recent_cutoff = timezone.now() - timedelta(seconds=60)
        if Complaint.objects.filter(
            reporter=user,
            category=category,
            city__iexact=city,
            locality__iexact=locality,
            title__iexact=title,
            created_at__gte=recent_cutoff,
        ).exists():
            raise serializers.ValidationError(
                "A duplicate submission was detected within the last minute. Please check your submitted complaints."
            )

        photos = request.FILES.getlist("photos")
        if len(photos) > 5:
            raise serializers.ValidationError({"photos": "You may upload at most 5 photos per submission."})
        for photo in photos:
            validate_image_file(photo)

        attrs["title"] = title
        attrs["city"] = city
        attrs["locality"] = locality
        attrs["address_description"] = attrs["address_description"].strip()
        attrs["photos"] = photos
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        request = self.context["request"]
        user = request.user
        category = validated_data["category"]
        department = category.default_department
        photos = validated_data.pop("photos", [])

        reference_number = generate_complaint_reference(validated_data["city"])
        sla_due_at = calculate_sla_deadline(
            department, category, validated_data["priority"]
        )

        complaint = Complaint.objects.create(
            reference_number=reference_number,
            reporter=user,
            category=category,
            department=department,
            title=validated_data["title"],
            description=validated_data["description"].strip(),
            city=validated_data["city"],
            locality=validated_data["locality"],
            address_description=validated_data["address_description"],
            latitude=validated_data.get("latitude"),
            longitude=validated_data.get("longitude"),
            priority=validated_data["priority"],
            status=Complaint.Status.SUBMITTED,
            support_count=1,
            related_complaint=validated_data.get("related_complaint"),
            duplicate_override_reason=validated_data.get("duplicate_override_reason", "").strip(),
            sla_due_at=sla_due_at,
        )

        ComplaintSupport.objects.create(complaint=complaint, user=user)
        ComplaintStatusHistory.objects.create(
            complaint=complaint,
            previous_status="",
            new_status=Complaint.Status.SUBMITTED,
            changed_by=user,
            reason="Complaint submitted by citizen.",
        )

        for photo in photos:
            ComplaintAttachment.objects.create(
                complaint=complaint,
                uploaded_by=user,
                attachment_type=ComplaintAttachment.AttachmentType.INITIAL_EVIDENCE,
                file=photo,
                original_filename=photo.name[:255],
                content_type=getattr(photo, "content_type", "image/jpeg")[:80],
                file_size_bytes=photo.size,
            )

        create_notification(
            recipient=user,
            complaint=complaint,
            notification_type=Notification.NotificationType.COMPLAINT_SUBMITTED,
            title=f"Complaint Submitted: {complaint.reference_number}",
            message=f"Your complaint '{complaint.title}' has been routed to {department.name}.",
        )

        record_audit_log(
            actor=user,
            action="COMPLAINT_CREATED",
            target_type="Complaint",
            target_id=complaint.id,
            summary=f"Created complaint {complaint.reference_number}",
            metadata={"category": category.code, "city": complaint.city},
            request=request,
        )
        return complaint


class DuplicateCheckSerializer(serializers.Serializer):
    category = serializers.IntegerField()
    city = serializers.CharField(max_length=100)
    locality = serializers.CharField(max_length=150)
    title = serializers.CharField(max_length=200)
    latitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True
    )
    longitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True
    )
