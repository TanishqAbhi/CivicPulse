from apps.audit.models import AuditLog


def get_client_ip(request):
    if not request:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def record_audit_log(
    *,
    actor,
    action,
    target_type,
    target_id,
    summary,
    metadata=None,
    request=None,
):
    """Persist an immutable audit trail entry for sensitive or operational actions."""
    return AuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        summary=summary[:300],
        metadata=metadata or {},
        ip_address=get_client_ip(request),
    )
