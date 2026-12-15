from django.db import models
from django.db.models import Q


class Department(models.Model):
    """Civic infrastructure department responsible for complaint resolution."""

    name = models.CharField(max_length=150, unique=True)
    code = models.CharField(max_length=20, unique=True)
    city = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    contact_email = models.EmailField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["city", "is_active"], name="idx_dept_city_active"),
        ]

    def __str__(self):
        return f"{self.name} ({self.code})"


class DepartmentCategory(models.Model):
    """Infrastructure issue category mapped to a default handling department."""

    name = models.CharField(max_length=150, unique=True)
    slug = models.SlugField(max_length=160, unique=True)
    code = models.CharField(max_length=30, unique=True)
    default_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="categories",
    )
    description = models.TextField(blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "Department categories"
        indexes = [
            models.Index(fields=["is_active", "display_order"], name="idx_cat_active_order"),
        ]

    def __str__(self):
        return self.name


class SLAConfiguration(models.Model):
    """Configurable service-level resolution and escalation windows by priority."""

    class Priority(models.TextChoices):
        CRITICAL = "CRITICAL", "Critical"
        HIGH = "HIGH", "High"
        MEDIUM = "MEDIUM", "Medium"
        LOW = "LOW", "Low"

    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="sla_configs",
    )
    category = models.ForeignKey(
        DepartmentCategory,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="sla_configs",
    )
    priority = models.CharField(max_length=16, choices=Priority.choices)
    resolution_hours = models.PositiveIntegerField()
    escalation_after_hours = models.PositiveIntegerField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["priority", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(resolution_hours__gt=0),
                name="chk_sla_resolution_hours_gt_0",
            ),
            models.CheckConstraint(
                condition=Q(escalation_after_hours__gt=0),
                name="chk_sla_escalation_hours_gt_0",
            ),
        ]
        indexes = [
            models.Index(fields=["priority", "is_active"], name="idx_sla_priority_active"),
        ]

    def __str__(self):
        scope = self.category.name if self.category else (self.department.name if self.department else "Platform Default")
        return f"{scope} - {self.priority} ({self.resolution_hours}h)"
