from django.contrib import admin

from apps.audit.models import AuditLog, MisuseReport

admin.site.register(AuditLog)
admin.site.register(MisuseReport)
