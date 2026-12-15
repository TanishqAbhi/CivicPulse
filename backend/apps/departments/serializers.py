from django.utils.text import slugify
from rest_framework import serializers

from apps.departments.models import Department, DepartmentCategory, SLAConfiguration


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = [
            "id",
            "name",
            "code",
            "city",
            "description",
            "contact_email",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_code(self, value):
        return value.strip().upper()


class DepartmentCategorySerializer(serializers.ModelSerializer):
    default_department_name = serializers.CharField(
        source="default_department.name", read_only=True
    )

    class Meta:
        model = DepartmentCategory
        fields = [
            "id",
            "name",
            "slug",
            "code",
            "default_department",
            "default_department_name",
            "description",
            "display_order",
            "is_active",
        ]
        read_only_fields = ["id", "slug"]

    def validate_code(self, value):
        return value.strip().upper()

    def create(self, validated_data):
        validated_data["slug"] = slugify(validated_data["name"])
        return super().create(validated_data)

    def update(self, instance, validated_data):
        if "name" in validated_data:
            validated_data["slug"] = slugify(validated_data["name"])
        return super().update(instance, validated_data)


class SLAConfigurationSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = SLAConfiguration
        fields = [
            "id",
            "department",
            "department_name",
            "category",
            "category_name",
            "priority",
            "resolution_hours",
            "escalation_after_hours",
            "is_active",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_at"]

    def validate(self, attrs):
        res_hrs = attrs.get(
            "resolution_hours", getattr(self.instance, "resolution_hours", None)
        )
        esc_hrs = attrs.get(
            "escalation_after_hours",
            getattr(self.instance, "escalation_after_hours", None),
        )
        if res_hrs is not None and esc_hrs is not None and esc_hrs > res_hrs:
            raise serializers.ValidationError(
                {
                    "escalation_after_hours": "Escalation threshold cannot exceed total resolution hours."
                }
            )
        return attrs
