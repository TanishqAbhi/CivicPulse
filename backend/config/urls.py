
"""Root URL configuration for CivicPulse India."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path, re_path
from django.views.static import serve


def root_overview(_request):
    """Return basic service metadata at the API root path."""
    return JsonResponse(
        {
            "application": "CivicPulse India",
            "status": "running",
            "api_base_url": "/api/v1/",
            "health_endpoint": "/api/v1/health/",
        }
    )


def health_check(_request):
    return JsonResponse(
        {
            "status": "ok",
            "service": "civicpulse-india-api",
        }
    )


urlpatterns = [
    path("", root_overview, name="root-overview"),
    path("admin/", admin.site.urls),
    path("api/v1/health/", health_check, name="health-check"),

    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.departments.urls")),
    path("api/v1/", include("apps.complaints.urls")),
    path("api/v1/", include("apps.assignments.urls")),
    path("api/v1/", include("apps.notifications.urls")),
    path("api/v1/", include("apps.analytics.urls")),
    path("api/v1/", include("apps.audit.urls")),
]

# Serve uploaded media files.
if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )
else:
    urlpatterns += [
        re_path(
            r"^media/(?P<path>.*)$",
            serve,
            {
                "document_root": settings.MEDIA_ROOT,
            },
            name="media",
        )
    ]
