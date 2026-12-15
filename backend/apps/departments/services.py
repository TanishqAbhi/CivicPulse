from datetime import timedelta
from django.utils import timezone

from apps.departments.models import SLAConfiguration

DEFAULT_SLA_HOURS = {
    "CRITICAL": (24, 18),
    "HIGH": (48, 36),
    "MEDIUM": (120, 96),
    "LOW": (240, 192),
}


def resolve_sla_policy(department, category, priority):
    """Return (resolution_hours, escalation_after_hours) with most specific match first."""
    candidates = [
        SLAConfiguration.objects.filter(
            category=category, priority=priority, is_active=True
        ).first(),
        SLAConfiguration.objects.filter(
            department=department, category__isnull=True, priority=priority, is_active=True
        ).first(),
        SLAConfiguration.objects.filter(
            department__isnull=True, category__isnull=True, priority=priority, is_active=True
        ).first(),
    ]
    for config in candidates:
        if config:
            return config.resolution_hours, config.escalation_after_hours
    return DEFAULT_SLA_HOURS.get(priority, (120, 96))


def calculate_sla_deadline(department, category, priority, from_dt=None):
    base = from_dt or timezone.now()
    resolution_hours, _ = resolve_sla_policy(department, category, priority)
    return base + timedelta(hours=resolution_hours)
