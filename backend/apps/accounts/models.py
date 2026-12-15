from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models

PHONE_VALIDATOR = RegexValidator(
    regex=r"^[6-9]\d{9}$",
    message="Enter a valid 10-digit Indian mobile number starting with 6-9.",
)


class UserManager(BaseUserManager):
    """Custom manager using email as the unique login identifier."""

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("role", User.Role.PLATFORM_ADMIN)
        extra_fields.setdefault("account_status", User.AccountStatus.ACTIVE)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """Primary authentication and role-bearing account model."""

    class Role(models.TextChoices):
        CITIZEN = "CITIZEN", "Citizen"
        OFFICER = "OFFICER", "Department Officer"
        DEPT_ADMIN = "DEPT_ADMIN", "Department Administrator"
        PLATFORM_ADMIN = "PLATFORM_ADMIN", "Platform Administrator"

    class AccountStatus(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        DEACTIVATED = "DEACTIVATED", "Deactivated"

    email = models.EmailField(unique=True, max_length=254)
    phone = models.CharField(
        max_length=15,
        unique=True,
        validators=[PHONE_VALIDATOR],
    )
    full_name = models.CharField(max_length=150)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CITIZEN,
        db_index=True,
    )
    account_status = models.CharField(
        max_length=20,
        choices=AccountStatus.choices,
        default=AccountStatus.ACTIVE,
        db_index=True,
    )
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    date_joined = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name", "phone"]

    class Meta:
        ordering = ["-date_joined"]
        indexes = [
            models.Index(fields=["role", "account_status"], name="idx_user_role_status"),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.role})"


class UserProfile(models.Model):
    """Extended profile details for citizens and department administrators."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    city = models.CharField(max_length=100, db_index=True)
    locality = models.CharField(max_length=150, db_index=True)
    address_line = models.CharField(max_length=255, blank=True)
    pincode = models.CharField(max_length=10, blank=True)
    managed_department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="administrators",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["city", "locality"], name="idx_profile_city_locality"),
        ]

    def __str__(self):
        return f"Profile: {self.user.email}"


class OfficerProfile(models.Model):
    """Department assignment, zone, and workload cap for field officers."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="officer_profile",
    )
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.PROTECT,
        related_name="officers",
    )
    employee_code = models.CharField(max_length=40, unique=True)
    designation = models.CharField(max_length=120, default="Field Engineer")
    city = models.CharField(max_length=100, db_index=True)
    assigned_zone = models.CharField(max_length=150, blank=True)
    max_active_workload = models.PositiveSmallIntegerField(default=15)
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["department", "employee_code"]
        indexes = [
            models.Index(fields=["department", "is_available"], name="idx_officer_dept_avail"),
        ]

    def __str__(self):
        return f"{self.user.full_name} [{self.employee_code}]"
