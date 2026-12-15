from collections import defaultdict
from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.assignments.models import Escalation
from apps.assignments.services import sync_overdue_complaints
from apps.audit.models import MisuseReport
from apps.common.permissions import IsActiveAccount, IsDeptOrPlatformAdmin
from apps.complaints.models import Complaint, ComplaintSupport


def _apply_common_filters(qs, params):
    city = params.get("city")
    if city:
        qs = qs.filter(city__iexact=city.strip())
    category = params.get("category")
    if category:
        qs = qs.filter(category_id=category)
    department = params.get("department")
    if department:
        qs = qs.filter(department_id=department)
    date_from = params.get("date_from")
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    date_to = params.get("date_to")
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)
    return qs


def _compute_monthly_trends(qs):
    buckets = defaultdict(lambda: {"total": 0, "resolved": 0})
    for created_at, status_val in qs.values_list("created_at", "status").iterator(chunk_size=1000):
        if not created_at:
            continue
        local_dt = timezone.localtime(created_at)
        key = local_dt.strftime("%Y-%m")
        buckets[key]["total"] += 1
        if status_val == Complaint.Status.RESOLVED:
            buckets[key]["resolved"] += 1
    return [
        {"month": month, "total": counts["total"], "resolved": counts["resolved"]}
        for month, counts in sorted(buckets.items())
    ]


def _avg_resolution_hours(qs):
    resolved_qs = qs.filter(
        status=Complaint.Status.RESOLVED, resolved_at__isnull=False
    ).annotate(
        duration=ExpressionWrapper(
            F("resolved_at") - F("created_at"), output_field=DurationField()
        )
    )
    agg = resolved_qs.aggregate(avg_duration=Avg("duration"))
    avg_dur = agg["avg_duration"]
    if not avg_dur:
        return None
    return round(avg_dur.total_seconds() / 3600.0, 2)


class PublicAnalyticsOverviewView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        sync_overdue_complaints()
        qs = _apply_common_filters(
            Complaint.objects.filter(is_public=True), request.query_params
        )

        counts = qs.aggregate(
            total_reported=Count("id"),
            verified_resolved=Count("id", filter=Q(status=Complaint.Status.RESOLVED)),
            rejected_count=Count("id", filter=Q(status=Complaint.Status.REJECTED)),
            in_progress_count=Count(
                "id",
                filter=Q(
                    status__in=[
                        Complaint.Status.ASSIGNED,
                        Complaint.Status.IN_PROGRESS,
                        Complaint.Status.RESOLUTION_SUBMITTED,
                    ]
                ),
            ),
            reopened_count=Count("id", filter=Q(status=Complaint.Status.REOPENED)),
            overdue_count=Count(
                "id",
                filter=Q(is_overdue=True)
                & ~Q(status__in=[Complaint.Status.RESOLVED, Complaint.Status.REJECTED]),
            ),
        )
        total = counts["total_reported"] or 0
        resolved = counts["verified_resolved"] or 0
        pending = max(0, total - resolved - (counts["rejected_count"] or 0))
        resolution_rate = round((resolved / total) * 100.0, 1) if total else 0.0

        top_categories = list(
            qs.values("category_id", "category__name")
            .annotate(
                total=Count("id"),
                resolved=Count("id", filter=Q(status=Complaint.Status.RESOLVED)),
            )
            .order_by("-total")[:9]
        )

        recurring_localities = list(
            qs.values("city", "locality")
            .annotate(
                total=Count("id"),
                open_count=Count(
                    "id",
                    filter=~Q(status__in=[Complaint.Status.RESOLVED, Complaint.Status.REJECTED]),
                ),
            )
            .order_by("-total")[:8]
        )

        monthly_trends = _compute_monthly_trends(qs)

        dept_perf_raw = (
            qs.values("department_id", "department__name")
            .annotate(
                total=Count("id"),
                resolved=Count("id", filter=Q(status=Complaint.Status.RESOLVED)),
                overdue=Count(
                    "id",
                    filter=Q(is_overdue=True)
                    & ~Q(status__in=[Complaint.Status.RESOLVED, Complaint.Status.REJECTED]),
                ),
                avg_dur=Avg(
                    ExpressionWrapper(
                        F("resolved_at") - F("created_at"), output_field=DurationField()
                    ),
                    filter=Q(status=Complaint.Status.RESOLVED, resolved_at__isnull=False),
                ),
            )
            .order_by("-total")
        )
        department_performance = [
            {
                "department_id": row["department_id"],
                "department_name": row["department__name"],
                "total": row["total"],
                "resolved": row["resolved"],
                "overdue": row["overdue"],
                "resolution_rate_pct": round((row["resolved"] / row["total"]) * 100.0, 1)
                if row["total"]
                else 0.0,
                "avg_resolution_hours": round(row["avg_dur"].total_seconds() / 3600.0, 2)
                if row["avg_dur"]
                else None,
            }
            for row in dept_perf_raw
        ]

        return Response(
            {
                "data_classification": "aggregated_public_non_pii",
                "is_demonstration_platform": True,
                "summary": {
                    "total_reported": total,
                    "verified_resolved": resolved,
                    "pending": pending,
                    "in_progress": counts["in_progress_count"],
                    "reopened": counts["reopened_count"],
                    "overdue": counts["overdue_count"],
                    "resolution_rate_pct": resolution_rate,
                    "avg_resolution_hours": _avg_resolution_hours(qs),
                },
                "top_categories": top_categories,
                "recurring_localities": recurring_localities,
                "monthly_trends": monthly_trends,
                "department_performance": department_performance,
            }
        )


class RoleDashboardOverviewView(APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        sync_overdue_complaints()
        user = request.user
        base_qs = _apply_common_filters(Complaint.objects.all(), request.query_params)

        if user.role == User.Role.CITIZEN:
            my_qs = base_qs.filter(reporter=user)
            agg = my_qs.aggregate(
                total_submitted=Count("id"),
                open_count=Count(
                    "id",
                    filter=Q(
                        status__in=[
                            Complaint.Status.SUBMITTED,
                            Complaint.Status.UNDER_REVIEW,
                            Complaint.Status.ACCEPTED,
                            Complaint.Status.ASSIGNED,
                        ]
                    ),
                ),
                in_progress_count=Count(
                    "id",
                    filter=Q(
                        status__in=[
                            Complaint.Status.IN_PROGRESS,
                            Complaint.Status.RESOLUTION_SUBMITTED,
                        ]
                    ),
                ),
                resolved_count=Count("id", filter=Q(status=Complaint.Status.RESOLVED)),
                reopened_count=Count("id", filter=Q(status=Complaint.Status.REOPENED)),
            )
            followed_count = ComplaintSupport.objects.filter(user=user).count()
            return Response({**agg, "followed_count": followed_count})

        if user.role == User.Role.OFFICER:
            off_qs = base_qs.filter(current_officer=user)
            agg = off_qs.aggregate(
                assigned_total=Count("id"),
                pending_acceptance=Count(
                    "id",
                    filter=Q(
                        assignments__officer=user,
                        assignments__is_active=True,
                        assignments__status="PENDING_ACCEPTANCE",
                    ),
                ),
                active_work=Count(
                    "id",
                    filter=Q(status__in=[Complaint.Status.ASSIGNED, Complaint.Status.IN_PROGRESS, Complaint.Status.REOPENED]),
                ),
                pending_verification=Count(
                    "id", filter=Q(status=Complaint.Status.RESOLUTION_SUBMITTED)
                ),
                completed=Count("id", filter=Q(status=Complaint.Status.RESOLVED)),
                overdue=Count(
                    "id",
                    filter=Q(is_overdue=True)
                    & ~Q(status__in=[Complaint.Status.RESOLVED, Complaint.Status.REJECTED]),
                ),
            )
            return Response(agg)

        # DEPT_ADMIN or PLATFORM_ADMIN
        scoped_qs = base_qs
        if user.role == User.Role.DEPT_ADMIN:
            managed_dept = getattr(getattr(user, "profile", None), "managed_department_id", None)
            scoped_qs = scoped_qs.filter(department_id=managed_dept) if managed_dept else scoped_qs.none()

        agg = scoped_qs.aggregate(
            total_received=Count("id"),
            pending_triage=Count(
                "id",
                filter=Q(status__in=[Complaint.Status.SUBMITTED, Complaint.Status.UNDER_REVIEW, Complaint.Status.ACCEPTED]),
            ),
            assigned=Count("id", filter=Q(status=Complaint.Status.ASSIGNED)),
            in_progress=Count(
                "id",
                filter=Q(status__in=[Complaint.Status.IN_PROGRESS, Complaint.Status.RESOLUTION_SUBMITTED]),
            ),
            resolved=Count("id", filter=Q(status=Complaint.Status.RESOLVED)),
            reopened=Count("id", filter=Q(reopened_count__gt=0)),
            overdue=Count(
                "id",
                filter=Q(is_overdue=True)
                & ~Q(status__in=[Complaint.Status.RESOLVED, Complaint.Status.REJECTED]),
            ),
        )
        total = agg["total_received"] or 0
        agg["resolution_rate_pct"] = round((agg["resolved"] / total) * 100.0, 1) if total else 0.0
        agg["overdue_pct"] = round((agg["overdue"] / total) * 100.0, 1) if total else 0.0
        agg["reopened_pct"] = round((agg["reopened"] / total) * 100.0, 1) if total else 0.0
        agg["avg_resolution_hours"] = _avg_resolution_hours(scoped_qs)

        if user.role == User.Role.PLATFORM_ADMIN:
            agg["total_users"] = User.objects.count()
            agg["open_escalations"] = Escalation.objects.filter(
                status__in=["OPEN", "ACKNOWLEDGED"]
            ).count()
            agg["pending_misuse_reports"] = MisuseReport.objects.filter(
                status=MisuseReport.ReportStatus.PENDING
            ).count()

        return Response(agg)


class CategoryAnalyticsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = _apply_common_filters(Complaint.objects.filter(is_public=True), request.query_params)
        rows = list(
            qs.values("category_id", "category__name", "category__code")
            .annotate(
                total=Count("id"),
                resolved=Count("id", filter=Q(status=Complaint.Status.RESOLVED)),
                overdue=Count(
                    "id",
                    filter=Q(is_overdue=True)
                    & ~Q(status__in=[Complaint.Status.RESOLVED, Complaint.Status.REJECTED]),
                ),
            )
            .order_by("-total")
        )
        return Response({"results": rows})


class DepartmentAnalyticsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = _apply_common_filters(Complaint.objects.filter(is_public=True), request.query_params)
        raw = (
            qs.values("department_id", "department__name", "department__code")
            .annotate(
                total=Count("id"),
                resolved=Count("id", filter=Q(status=Complaint.Status.RESOLVED)),
                overdue=Count(
                    "id",
                    filter=Q(is_overdue=True)
                    & ~Q(status__in=[Complaint.Status.RESOLVED, Complaint.Status.REJECTED]),
                ),
                avg_dur=Avg(
                    ExpressionWrapper(
                        F("resolved_at") - F("created_at"), output_field=DurationField()
                    ),
                    filter=Q(status=Complaint.Status.RESOLVED, resolved_at__isnull=False),
                ),
            )
            .order_by("-total")
        )
        results = [
            {
                "department_id": r["department_id"],
                "department_name": r["department__name"],
                "department_code": r["department__code"],
                "total": r["total"],
                "resolved": r["resolved"],
                "overdue": r["overdue"],
                "resolution_rate_pct": round((r["resolved"] / r["total"]) * 100.0, 1)
                if r["total"]
                else 0.0,
                "avg_resolution_hours": round(r["avg_dur"].total_seconds() / 3600.0, 2)
                if r["avg_dur"]
                else None,
            }
            for r in raw
        ]
        return Response({"results": results})


class TrendsAnalyticsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = _apply_common_filters(Complaint.objects.filter(is_public=True), request.query_params)
        return Response({"results": _compute_monthly_trends(qs)})


class OfficerWorkloadAnalyticsView(APIView):
    permission_classes = [IsDeptOrPlatformAdmin]

    def get(self, request):
        qs = User.objects.filter(role=User.Role.OFFICER).select_related(
            "officer_profile", "officer_profile__department"
        )
        if request.user.role == User.Role.DEPT_ADMIN:
            managed_dept = getattr(getattr(request.user, "profile", None), "managed_department_id", None)
            qs = qs.filter(officer_profile__department_id=managed_dept) if managed_dept else qs.none()

        rows = (
            qs.annotate(
                active_count=Count(
                    "assigned_complaints",
                    filter=Q(
                        assigned_complaints__status__in=[
                            Complaint.Status.ASSIGNED,
                            Complaint.Status.IN_PROGRESS,
                            Complaint.Status.RESOLUTION_SUBMITTED,
                            Complaint.Status.REOPENED,
                        ]
                    ),
                ),
                resolved_count=Count(
                    "assigned_complaints",
                    filter=Q(assigned_complaints__status=Complaint.Status.RESOLVED),
                ),
                overdue_count=Count(
                    "assigned_complaints",
                    filter=Q(assigned_complaints__is_overdue=True)
                    & ~Q(
                        assigned_complaints__status__in=[
                            Complaint.Status.RESOLVED,
                            Complaint.Status.REJECTED,
                        ]
                    ),
                ),
            )
            .order_by("-active_count", "full_name")
        )
        results = [
            {
                "officer_id": o.id,
                "full_name": o.full_name,
                "employee_code": o.officer_profile.employee_code if hasattr(o, "officer_profile") else "",
                "department_name": o.officer_profile.department.name if hasattr(o, "officer_profile") else "",
                "max_active_workload": o.officer_profile.max_active_workload if hasattr(o, "officer_profile") else 15,
                "active_count": o.active_count,
                "resolved_count": o.resolved_count,
                "overdue_count": o.overdue_count,
            }
            for o in rows
        ]
        return Response({"results": results})
