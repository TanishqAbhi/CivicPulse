from rest_framework import serializers

from apps.notifications.models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    complaint_reference = serializers.CharField(
        source="complaint.reference_number", read_only=True, default=None
    )

    class Meta:
        model = Notification
        fields = [
            "id",
            "complaint",
            "complaint_reference",
            "notification_type",
            "title",
            "message",
            "is_read",
            "read_at",
            "created_at",
        ]
        read_only_fields = fields
