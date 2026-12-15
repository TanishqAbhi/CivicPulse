from django.contrib import admin

from apps.departments.models import Department, DepartmentCategory, SLAConfiguration

admin.site.register(Department)
admin.site.register(DepartmentCategory)
admin.site.register(SLAConfiguration)
