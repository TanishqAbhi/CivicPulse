from django.contrib import admin

from apps.assignments.models import (
    ComplaintAssignment,
    ComplaintStatusHistory,
    Escalation,
)

admin.site.register(ComplaintAssignment)
admin.site.register(ComplaintStatusHistory)
admin.site.register(Escalation)
