from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

from apps.accounts.models import OfficerProfile, User, UserProfile
from apps.departments.models import Department


def normalize_phone(value):
    digits = "".join(ch for ch in (value or "") if ch.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits


class UserProfileSerializer(serializers.ModelSerializer):
    managed_department_name = serializers.CharField(
        source="managed_department.name", read_only=True
    )

    class Meta:
        model = UserProfile
        fields = [
            "city",
            "locality",
            "address_line",
            "pincode",
            "managed_department",
            "managed_department_name",
        ]


class OfficerProfileSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    department_code = serializers.CharField(source="department.code", read_only=True)

    class Meta:
        model = OfficerProfile
        fields = [
            "id",
            "department",
            "department_name",
            "department_code",
            "employee_code",
            "designation",
            "city",
            "assigned_zone",
            "max_active_workload",
            "is_available",
        ]


class UserSerializer(serializers.ModelSerializer):
    profile = UserProfileSerializer(read_only=True)
    officer_profile = OfficerProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "phone",
            "full_name",
            "role",
            "account_status",
            "date_joined",
            "profile",
            "officer_profile",
        ]
        read_only_fields = fields


class RegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    phone = serializers.CharField(max_length=20)
    password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True, min_length=8)
    city = serializers.CharField(max_length=100)
    locality = serializers.CharField(max_length=150)
    address_line = serializers.CharField(max_length=255, required=False, allow_blank=True)
    pincode = serializers.CharField(max_length=10, required=False, allow_blank=True)

    def validate_email(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(email=normalized).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return normalized

    def validate_phone(self, value):
        normalized = normalize_phone(value)
        if len(normalized) != 10 or normalized[0] not in "6789":
            raise serializers.ValidationError(
                "Enter a valid 10-digit Indian mobile number starting with 6-9."
            )
        if User.objects.filter(phone=normalized).exists():
            raise serializers.ValidationError("An account with this mobile number already exists.")
        return normalized

    def validate_full_name(self, value):
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError("Full name must be at least 2 characters.")
        return cleaned

    def validate(self, attrs):
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        temp_user = User(
            email=attrs.get("email", ""),
            full_name=attrs.get("full_name", ""),
            phone=attrs.get("phone", ""),
        )
        validate_password(attrs["password"], user=temp_user)
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        user = User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            full_name=validated_data["full_name"],
            phone=validated_data["phone"],
            role=User.Role.CITIZEN,
            account_status=User.AccountStatus.ACTIVE,
        )
        UserProfile.objects.create(
            user=user,
            city=validated_data["city"].strip(),
            locality=validated_data["locality"].strip(),
            address_line=validated_data.get("address_line", "").strip(),
            pincode=validated_data.get("pincode", "").strip(),
        )
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        email = attrs["email"].strip().lower()
        password = attrs["password"]
        request = self.context.get("request")
        user = authenticate(request=request, username=email, password=password)
        if user is None:
            raise serializers.ValidationError("Invalid email or password.")
        if not user.is_active or user.account_status != User.AccountStatus.ACTIVE:
            raise serializers.ValidationError(
                "Your account is suspended or deactivated. Please contact support."
            )
        attrs["user"] = user
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)

    def validate_current_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate(self, attrs):
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "New passwords do not match."})
        validate_password(attrs["new_password"], user=self.context["request"].user)
        return attrs


class ProfileUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, required=False)
    phone = serializers.CharField(max_length=20, required=False)
    city = serializers.CharField(max_length=100, required=False)
    locality = serializers.CharField(max_length=150, required=False)
    address_line = serializers.CharField(max_length=255, required=False, allow_blank=True)
    pincode = serializers.CharField(max_length=10, required=False, allow_blank=True)

    def validate_phone(self, value):
        user = self.context["request"].user
        normalized = normalize_phone(value)
        if len(normalized) != 10 or normalized[0] not in "6789":
            raise serializers.ValidationError(
                "Enter a valid 10-digit Indian mobile number starting with 6-9."
            )
        if User.objects.filter(phone=normalized).exclude(pk=user.pk).exists():
            raise serializers.ValidationError("This mobile number is already registered.")
        return normalized

    @transaction.atomic
    def update(self, instance, validated_data):
        if "full_name" in validated_data:
            instance.full_name = validated_data["full_name"].strip()
        if "phone" in validated_data:
            instance.phone = validated_data["phone"]
        instance.save(update_fields=["full_name", "phone", "updated_at"])

        profile, _ = UserProfile.objects.get_or_create(
            user=instance, defaults={"city": "Hyderabad", "locality": "General"}
        )
        for field in ("city", "locality", "address_line", "pincode"):
            if field in validated_data:
                setattr(profile, field, validated_data[field].strip())
        profile.save()
        return instance


class AdminUserCreateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=20)
    password = serializers.CharField(write_only=True, min_length=8)
    role = serializers.ChoiceField(choices=User.Role.choices)
    city = serializers.CharField(max_length=100)
    locality = serializers.CharField(max_length=150, required=False, allow_blank=True, default="Central")
    department_id = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )
    employee_code = serializers.CharField(max_length=40, required=False, allow_blank=True)
    designation = serializers.CharField(max_length=120, required=False, allow_blank=True, default="Field Engineer")
    assigned_zone = serializers.CharField(max_length=150, required=False, allow_blank=True)
    max_active_workload = serializers.IntegerField(min_value=1, max_value=100, required=False, default=15)

    def validate_email(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(email=normalized).exists():
            raise serializers.ValidationError("Email already registered.")
        return normalized

    def validate_phone(self, value):
        normalized = normalize_phone(value)
        if len(normalized) != 10 or normalized[0] not in "6789":
            raise serializers.ValidationError("Invalid 10-digit Indian mobile number.")
        if User.objects.filter(phone=normalized).exists():
            raise serializers.ValidationError("Mobile number already registered.")
        return normalized

    def validate(self, attrs):
        role = attrs["role"]
        dept = attrs.get("department_id")
        if role in (User.Role.OFFICER, User.Role.DEPT_ADMIN) and not dept:
            raise serializers.ValidationError(
                {"department_id": "Department is required for Officer and Department Admin accounts."}
            )
        if role == User.Role.OFFICER:
            emp_code = (attrs.get("employee_code") or "").strip()
            if not emp_code:
                raise serializers.ValidationError(
                    {"employee_code": "Employee code is required for Officer accounts."}
                )
            if OfficerProfile.objects.filter(employee_code=emp_code).exists():
                raise serializers.ValidationError(
                    {"employee_code": "Employee code already exists."}
                )
        validate_password(attrs["password"])
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        role = validated_data["role"]
        dept = validated_data.get("department_id")
        user = User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            full_name=validated_data["full_name"].strip(),
            phone=validated_data["phone"],
            role=role,
            account_status=User.AccountStatus.ACTIVE,
            is_staff=(role == User.Role.PLATFORM_ADMIN),
        )
        UserProfile.objects.create(
            user=user,
            city=validated_data["city"].strip(),
            locality=validated_data.get("locality", "Central").strip(),
            managed_department=dept if role == User.Role.DEPT_ADMIN else None,
        )
        if role == User.Role.OFFICER:
            OfficerProfile.objects.create(
                user=user,
                department=dept,
                employee_code=validated_data["employee_code"].strip(),
                designation=validated_data.get("designation", "Field Engineer").strip(),
                city=validated_data["city"].strip(),
                assigned_zone=validated_data.get("assigned_zone", "").strip(),
                max_active_workload=validated_data.get("max_active_workload", 15),
            )
        return user


class AdminUserUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=User.Role.choices, required=False)
    account_status = serializers.ChoiceField(choices=User.AccountStatus.choices, required=False)
    managed_department = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )
    is_available = serializers.BooleanField(required=False)
    max_active_workload = serializers.IntegerField(min_value=1, max_value=100, required=False)

    @transaction.atomic
    def update(self, instance, validated_data):
        if "role" in validated_data:
            instance.role = validated_data["role"]
            instance.is_staff = instance.role == User.Role.PLATFORM_ADMIN
        if "account_status" in validated_data:
            instance.account_status = validated_data["account_status"]
            instance.is_active = instance.account_status == User.AccountStatus.ACTIVE
        instance.save()

        if "managed_department" in validated_data:
            profile, _ = UserProfile.objects.get_or_create(
                user=instance, defaults={"city": "Hyderabad", "locality": "Central"}
            )
            profile.managed_department = validated_data["managed_department"]
            profile.save(update_fields=["managed_department", "updated_at"])

        if hasattr(instance, "officer_profile"):
            officer_profile = instance.officer_profile
            changed = False
            for field in ("is_available", "max_active_workload"):
                if field in validated_data:
                    setattr(officer_profile, field, validated_data[field])
                    changed = True
            if changed:
                officer_profile.save()
        return instance
