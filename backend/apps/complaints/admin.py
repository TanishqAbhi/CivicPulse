from django.contrib import admin

from apps.complaints.models import (
    Complaint,
    ComplaintAttachment,
    ComplaintComment,
    ComplaintSequence,
    ComplaintSupport,
)

admin.site.register(ComplaintSequence)
admin.site.register(Complaint)
admin.site.register(ComplaintAttachment)
admin.site.register(ComplaintComment)
admin.site.register(ComplaintSupport)
