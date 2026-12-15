from apps.notifications.models import Notification


def create_notification(*, recipient, title, message, notification_type="GENERAL", complaint=None):
    """Persist an in-app notification for a user."""
    if not recipient:
        return None
    return Notification.objects.create(
        recipient=recipient,
        complaint=complaint,
        notification_type=notification_type,
        title=title[:180],
        message=message,
    )
