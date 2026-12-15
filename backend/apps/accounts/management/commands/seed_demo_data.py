from datetime import timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import OfficerProfile, User, UserProfile
from apps.assignments.models import (
    ComplaintAssignment,
    ComplaintStatusHistory,
    Escalation,
)
from apps.complaints.models import Complaint, ComplaintComment, ComplaintSupport
from apps.complaints.services import generate_complaint_reference
from apps.departments.models import Department, DepartmentCategory, SLAConfiguration
from apps.notifications.models import Notification


class Command(BaseCommand):
    help = "Seed realistic demonstration data for CivicPulse India (non-government demo)."

    @transaction.atomic
    def handle(self, *args, **options):
        if Complaint.objects.exists():
            self.stdout.write(
                self.style.WARNING("Demonstration complaints already exist; skipping duplicate seed.")
            )
            return

        departments_data = [
            ("Roads & Pavements", "ROADS", "All Cities", "roads@civicpulse.demo"),
            ("Water Supply & Pipelines", "WATER", "All Cities", "water@civicpulse.demo"),
            ("Solid Waste Management", "WASTE", "All Cities", "waste@civicpulse.demo"),
            ("Drainage & Sewage Network", "DRAIN", "All Cities", "drainage@civicpulse.demo"),
            ("Streetlights & Electrical", "LIGHT", "All Cities", "lighting@civicpulse.demo"),
            ("Public Sanitation & Civic Assets", "SANIT", "All Cities", "sanitation@civicpulse.demo"),
        ]
        depts = {}
        for name, code, city, email in departments_data:
            dept, _ = Department.objects.get_or_create(
                code=code,
                defaults={"name": name, "city": city, "contact_email": email, "is_active": True},
            )
            depts[code] = dept

        categories_data = [
            ("Road and pothole problems", "road-and-pothole-problems", "CAT_ROADS", "ROADS", 1),
            ("Water supply and leakage", "water-supply-and-leakage", "CAT_WATER", "WATER", 2),
            ("Garbage and waste management", "garbage-and-waste-management", "CAT_WASTE", "WASTE", 3),
            ("Drainage and sewage", "drainage-and-sewage", "CAT_DRAIN", "DRAIN", 4),
            ("Streetlights and electricity infrastructure", "streetlights-and-electricity", "CAT_LIGHT", "LIGHT", 5),
            ("Public sanitation", "public-sanitation", "CAT_SANIT", "SANIT", 6),
            ("Footpaths and pedestrian safety", "footpaths-and-pedestrian-safety", "CAT_FOOTPATH", "ROADS", 7),
            ("Public property damage", "public-property-damage", "CAT_PROPERTY", "SANIT", 8),
            ("Other infrastructure issues", "other-infrastructure-issues", "CAT_OTHER", "ROADS", 9),
        ]
        cats = {}
        for name, slug, code, dept_code, order in categories_data:
            cat, _ = DepartmentCategory.objects.get_or_create(
                code=code,
                defaults={
                    "name": name,
                    "slug": slug,
                    "default_department": depts[dept_code],
                    "display_order": order,
                    "is_active": True,
                },
            )
            cats[code] = cat

        # Default demonstration SLA configuration
        for priority, res_h, esc_h in [
            ("CRITICAL", 24, 16),
            ("HIGH", 48, 36),
            ("MEDIUM", 120, 96),
            ("LOW", 240, 192),
        ]:
            SLAConfiguration.objects.get_or_create(
                department=None,
                category=None,
                priority=priority,
                defaults={"resolution_hours": res_h, "escalation_after_hours": esc_h},
            )

        demo_pw = "CivicDemo@2026"

        def ensure_user(email, full_name, phone, role, city, locality, dept=None, emp_code=None, zone=""):
            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    "full_name": full_name,
                    "phone": phone,
                    "role": role,
                    "account_status": User.AccountStatus.ACTIVE,
                    "is_staff": role == User.Role.PLATFORM_ADMIN,
                },
            )
            if created:
                user.set_password(demo_pw)
                user.save()
            UserProfile.objects.get_or_create(
                user=user,
                defaults={
                    "city": city,
                    "locality": locality,
                    "managed_department": dept if role == User.Role.DEPT_ADMIN else None,
                },
            )
            if role == User.Role.OFFICER and dept and emp_code:
                OfficerProfile.objects.get_or_create(
                    user=user,
                    defaults={
                        "department": dept,
                        "employee_code": emp_code,
                        "designation": "Field Infrastructure Engineer",
                        "city": city,
                        "assigned_zone": zone,
                    },
                )
            return user

        platform_admin = ensure_user(
            "admin@civicpulse.demo", "Vikramaditya Rao (Demo)", "9000000001",
            User.Role.PLATFORM_ADMIN, "Hyderabad", "Banjara Hills",
        )
        roads_admin = ensure_user(
            "roads.admin@civicpulse.demo", "Nandini Kulkarni (Demo)", "9000000002",
            User.Role.DEPT_ADMIN, "Hyderabad", "Jubilee Hills", depts["ROADS"],
        )
        water_admin = ensure_user(
            "water.admin@civicpulse.demo", "Suresh Menon (Demo)", "9000000003",
            User.Role.DEPT_ADMIN, "Bengaluru", "Indiranagar", depts["WATER"],
        )
        waste_admin = ensure_user(
            "waste.admin@civicpulse.demo", "Ritu Deshmukh (Demo)", "9000000004",
            User.Role.DEPT_ADMIN, "Pune", "Kothrud", depts["WASTE"],
        )

        off_roads = ensure_user(
            "officer.roads@civicpulse.demo", "Arjun Reddy (Demo)", "9000000011",
            User.Role.OFFICER, "Hyderabad", "Madhapur", depts["ROADS"], "EMP-RD-101", "West Zone",
        )
        off_water = ensure_user(
            "officer.water@civicpulse.demo", "Meera Krishnan (Demo)", "9000000012",
            User.Role.OFFICER, "Bengaluru", "Indiranagar", depts["WATER"], "EMP-WT-204", "East Zone",
        )
        off_waste = ensure_user(
            "officer.waste@civicpulse.demo", "Pranav Joshi (Demo)", "9000000013",
            User.Role.OFFICER, "Pune", "Kothrud", depts["WASTE"], "EMP-WS-309", "Central Ward",
        )
        off_light = ensure_user(
            "officer.light@civicpulse.demo", "Farhan Siddiqui (Demo)", "9000000014",
            User.Role.OFFICER, "Mumbai", "Andheri West", depts["LIGHT"], "EMP-LT-402", "Western Suburbs",
        )

        c1 = ensure_user(
            "aarav@civicpulse.demo", "Aarav Sharma (Demo)", "9000000021",
            User.Role.CITIZEN, "Hyderabad", "Madhapur",
        )
        c2 = ensure_user(
            "priya@civicpulse.demo", "Priya Nair (Demo)", "9000000022",
            User.Role.CITIZEN, "Bengaluru", "Indiranagar",
        )
        c3 = ensure_user(
            "rohan@civicpulse.demo", "Rohan Kulkarni (Demo)", "9000000023",
            User.Role.CITIZEN, "Pune", "Kothrud",
        )

        now = timezone.now()
        sample_specs = [
            {
                "title": "Deep carriageway pothole near Madhapur Metro Pillar 14",
                "desc": "Wide crater spanning two lanes causing peak-hour bottlenecks and sudden braking hazards.",
                "cat": "CAT_ROADS", "city": "Hyderabad", "loc": "Madhapur",
                "addr": "Opposite Metro Pillar 14, Hitech City Road",
                "lat": Decimal("17.448294"), "lng": Decimal("78.391487"),
                "priority": "CRITICAL", "status": "IN_PROGRESS", "reporter": c1,
                "officer": off_roads, "admin": roads_admin, "days_ago": 4, "overdue": True, "supports": 14,
            },
            {
                "title": "Potable water pipeline leak flooding 100ft Road junction",
                "desc": "Continuous leakage near valve chamber wasting clean water and damaging asphalt.",
                "cat": "CAT_WATER", "city": "Bengaluru", "loc": "Indiranagar",
                "addr": "100 Feet Road near 12th Main Signal",
                "lat": Decimal("12.978369"), "lng": Decimal("77.640836"),
                "priority": "HIGH", "status": "ASSIGNED", "reporter": c2,
                "officer": off_water, "admin": water_admin, "days_ago": 1, "overdue": False, "supports": 9,
            },
            {
                "title": "Overflowing community waste bin behind Paud Road Market",
                "desc": "Uncollected mixed waste spilling onto footpath for the past three days.",
                "cat": "CAT_WASTE", "city": "Pune", "loc": "Kothrud",
                "addr": "Near Paud Road Vegetable Market Lane 2",
                "lat": Decimal("18.507351"), "lng": Decimal("73.807654"),
                "priority": "HIGH", "status": "RESOLVED", "reporter": c3,
                "officer": off_waste, "admin": waste_admin, "days_ago": 12, "resolved_days": 10, "overdue": False, "supports": 7,
            },
            {
                "title": "Non-functional LED streetlights along Link Road stretch",
                "desc": "Eight consecutive poles dark since Tuesday creating pedestrian safety risk.",
                "cat": "CAT_LIGHT", "city": "Mumbai", "loc": "Andheri West",
                "addr": "Link Road between DN Nagar and Lokhandwala",
                "lat": Decimal("19.136322"), "lng": Decimal("72.827660"),
                "priority": "MEDIUM", "status": "RESOLUTION_SUBMITTED", "reporter": c1,
                "officer": off_light, "admin": platform_admin, "days_ago": 6, "overdue": False, "supports": 11,
            },
            {
                "title": "Choked stormwater drain causing waterlogging near Kondapur Circle",
                "desc": "Silt and plastic debris blocking inlet grates before monsoon showers.",
                "cat": "CAT_DRAIN", "city": "Hyderabad", "loc": "Kondapur",
                "addr": "Botanical Garden Junction, Kondapur",
                "lat": Decimal("17.460012"), "lng": Decimal("78.365210"),
                "priority": "HIGH", "status": "SUBMITTED", "reporter": c1,
                "officer": None, "admin": roads_admin, "days_ago": 0, "overdue": False, "supports": 5,
            },
            {
                "title": "Broken pedestrian footpath slabs outside Koramangala BDA Complex",
                "desc": "Uneven concrete slabs and exposed rebar forcing pedestrians onto traffic lane.",
                "cat": "CAT_FOOTPATH", "city": "Bengaluru", "loc": "Koramangala",
                "addr": "3rd Block, near BDA Complex Bus Stop",
                "lat": Decimal("12.934533"), "lng": Decimal("77.626579"),
                "priority": "MEDIUM", "status": "RESOLVED", "reporter": c2,
                "officer": off_roads, "admin": roads_admin, "days_ago": 20, "resolved_days": 17, "overdue": False, "supports": 6,
            },
            {
                "title": "Damaged public toilet water connection at Adyar Bus Terminus",
                "desc": "No running water inside sanitation block causing hygiene issues for commuters.",
                "cat": "CAT_SANIT", "city": "Chennai", "loc": "Adyar",
                "addr": "Adyar Bus Terminus East Gate",
                "lat": Decimal("13.006752"), "lng": Decimal("80.256499"),
                "priority": "MEDIUM", "status": "UNDER_REVIEW", "reporter": c2,
                "officer": None, "admin": platform_admin, "days_ago": 2, "overdue": False, "supports": 4,
            },
            {
                "title": "Recurring sewage backflow near Banjara Hills Road No 12",
                "desc": "Manhole overflowing periodically during evening peak usage.",
                "cat": "CAT_DRAIN", "city": "Hyderabad", "loc": "Banjara Hills",
                "addr": "Road No 12, opposite Virinchi Hospital lane",
                "lat": Decimal("17.412627"), "lng": Decimal("78.444191"),
                "priority": "CRITICAL", "status": "REOPENED", "reporter": c1,
                "officer": off_water, "admin": water_admin, "days_ago": 8, "overdue": True, "supports": 16,
            },
            {
                "title": "Sunken road patch near Hinjewadi Phase 1 Flyover",
                "desc": "Asphalt depression after utility trenching not resurfaced properly.",
                "cat": "CAT_ROADS", "city": "Pune", "loc": "Hinjewadi",
                "addr": "Phase 1 Main Approach Road",
                "lat": Decimal("18.591272"), "lng": Decimal("73.738909"),
                "priority": "MEDIUM", "status": "RESOLVED", "reporter": c3,
                "officer": off_roads, "admin": roads_admin, "days_ago": 35, "resolved_days": 32, "overdue": False, "supports": 8,
            },
            {
                "title": "Vandalized park railing and bench lighting in Sector 10",
                "desc": "Broken iron perimeter fencing near children play zone.",
                "cat": "CAT_PROPERTY", "city": "New Delhi", "loc": "Dwarka",
                "addr": "Dwarka Sector 10 District Park Gate 2",
                "lat": Decimal("28.582300"), "lng": Decimal("77.059800"),
                "priority": "LOW", "status": "ACCEPTED", "reporter": c3,
                "officer": None, "admin": platform_admin, "days_ago": 3, "overdue": False, "supports": 3,
            },
        ]

        for idx, spec in enumerate(sample_specs):
            cat = cats[spec["cat"]]
            dept = cat.default_department
            created_ts = now - timedelta(days=spec["days_ago"], hours=idx)
            sla_due = created_ts + timedelta(hours=24 if spec["priority"] == "CRITICAL" else 48 if spec["priority"] == "HIGH" else 120)
            resolved_ts = (
                now - timedelta(days=spec["resolved_days"])
                if "resolved_days" in spec
                else None
            )

            cmp_obj = Complaint.objects.create(
                reference_number=generate_complaint_reference(spec["city"]),
                reporter=spec["reporter"],
                category=cat,
                department=dept,
                current_officer=spec["officer"],
                title=spec["title"],
                description=spec["desc"],
                city=spec["city"],
                locality=spec["loc"],
                address_description=spec["addr"],
                latitude=spec["lat"],
                longitude=spec["lng"],
                priority=spec["priority"],
                status=spec["status"],
                support_count=spec["supports"],
                sla_due_at=sla_due,
                is_overdue=spec["overdue"],
                resolved_at=resolved_ts,
                reopened_count=1 if spec["status"] == "REOPENED" else 0,
            )
            Complaint.objects.filter(pk=cmp_obj.pk).update(created_at=created_ts)

            ComplaintSupport.objects.create(complaint=cmp_obj, user=spec["reporter"])
            ComplaintStatusHistory.objects.create(
                complaint=cmp_obj,
                previous_status="",
                new_status="SUBMITTED",
                changed_by=spec["reporter"],
                reason="Initial citizen submission (demo dataset).",
            )
            if spec["status"] != "SUBMITTED":
                ComplaintStatusHistory.objects.create(
                    complaint=cmp_obj,
                    previous_status="SUBMITTED",
                    new_status=spec["status"],
                    changed_by=spec["officer"] or spec["admin"],
                    reason="Workflow progress recorded in demo seed.",
                )

            if spec["officer"]:
                ComplaintAssignment.objects.create(
                    complaint=cmp_obj,
                    officer=spec["officer"],
                    assigned_by=spec["admin"],
                    status=(
                        "COMPLETED"
                        if spec["status"] == "RESOLVED"
                        else "ACCEPTED"
                        if spec["status"] in ("IN_PROGRESS", "RESOLUTION_SUBMITTED", "REOPENED")
                        else "PENDING_ACCEPTANCE"
                    ),
                    inspection_notes="Initial field survey logged by assigned engineer.",
                    is_active=spec["status"] != "RESOLVED",
                    responded_at=created_ts + timedelta(hours=3),
                    completed_at=resolved_ts,
                )

            if spec["overdue"]:
                Escalation.objects.create(
                    complaint=cmp_obj,
                    escalation_level=1,
                    trigger_type=Escalation.TriggerType.SLA_BREACH,
                    reason="Demonstration SLA breach escalation.",
                    status=Escalation.EscalationStatus.OPEN,
                )

            ComplaintComment.objects.create(
                complaint=cmp_obj,
                author=spec["reporter"],
                body="Requesting timely inspection and barricade placement if needed.",
                is_internal_note=False,
            )

        Notification.objects.create(
            recipient=c1,
            title="Welcome to CivicPulse India (Demo)",
            message="Track your submitted infrastructure issues and verify completed resolutions.",
            notification_type=Notification.NotificationType.GENERAL,
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(sample_specs)} demo complaints, 6 departments, 9 categories, and role accounts (password: {demo_pw})."
            )
        )
