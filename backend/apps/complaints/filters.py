import django_filters

from apps.complaints.models import Complaint


class ComplaintFilter(django_filters.FilterSet):
    city = django_filters.CharFilter(field_name="city", lookup_expr="iexact")
    locality = django_filters.CharFilter(field_name="locality", lookup_expr="icontains")
    category = django_filters.NumberFilter(field_name="category_id")
    department = django_filters.NumberFilter(field_name="department_id")
    status = django_filters.CharFilter(field_name="status", lookup_expr="iexact")
    priority = django_filters.CharFilter(field_name="priority", lookup_expr="iexact")
    is_overdue = django_filters.BooleanFilter(field_name="is_overdue")
    date_from = django_filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    date_to = django_filters.DateFilter(field_name="created_at", lookup_expr="date__lte")

    class Meta:
        model = Complaint
        fields = [
            "city",
            "locality",
            "category",
            "department",
            "status",
            "priority",
            "is_overdue",
            "date_from",
            "date_to",
        ]
