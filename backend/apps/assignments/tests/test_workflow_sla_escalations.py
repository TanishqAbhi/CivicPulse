from datetime import timedelta
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import OfficerProfile, User, UserProfile
from apps.assignments.models import ComplaintStatusHistory, Escalation
from apps.complaints.models import Complaint
from apps.departments.models import Department, DepartmentCategory, SLAConfiguration
from apps.notifications.models import Notification


class WorkflowSLAEscalationAnalyticsTests(APITestCase):
    def setUp(self):
        self.dept = Department.objects.create(
            name="Water Supply & Pipelines", code="WATER", city="Bengaluru"
        )
        self.category = DepartmentCategory.objects.create(
            name="Water supply and leakage",
            slug="water-supply-and-leakage",
            code="CAT_WATER",
            default_department=self.dept,
        )
        SLAConfiguration.objects.create(
            department=self.dept,
            priority="CRITICAL",
            resolution_hours=24,
            escalation_after_hours=12,
        )

        self.citizen = User.objects.create_user(
            email="citizen.blr@example.com",
            password="Password@123",
            full_name="Karthik Nair",
            phone="9880011223",
            role=User.Role.CITIZEN,
        )
        UserProfile.objects.create(user=self.citizen, city="Bengaluru", locality="Indiranagar")

        self.dept_admin = User.objects.create_user(
            email="water.admin@civicpulse.demo",
            password="Password@123",
            full_name="Water Admin",
            phone="9880011224",
            role=User.Role.DEPT_ADMIN,
        )
        UserProfile.objects.create(
            user=self.dept_admin,
            city="Bengaluru",
            locality="Indiranagar",
            managed_department=self.dept,
        )

        self.officer = User.objects.create_user(
            email="water.eng@civicpulse.demo",
            password="Password@123",
            full_name="Meera Krishnan",
            phone="9880011225",
            role=User.Role.OFFICER,
        )
        UserProfile.objects.create(user=self.officer, city="Bengaluru", locality="Indiranagar")
        OfficerProfile.objects.create(
            user=self.officer,
            department=self.dept,
            employee_code="EMP-BLR-W01",
            city="Bengaluru",
        )

    def test_end_to_end_workflow_reopen_sla_and_analytics(self):
        # 1. Citizen submits complaint
        self.client.force_authenticate(user=self.citizen)
        create_res = self.client.post(
            reverse("complaint-list"),
            {
                "title": "Main water pipeline burst near 100ft Road",
                "description": "Continuous potable water flooding the junction since morning.",
                "category": self.category.id,
                "city": "Bengaluru",
                "locality": "Indiranagar",
                "address_description": "100 Feet Road, near 12th Main signal",
                "priority": "CRITICAL",
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        cid = create_res.data["id"]

        # Citizen cannot jump directly to RESOLVED before RESOLUTION_SUBMITTED
        bad_trans = self.client.post(
            reverse("complaint-transition", kwargs={"pk": cid}),
            {"target_status": "RESOLVED"},
            format="json",
        )
        self.assertEqual(bad_trans.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. Dept Admin accepts & assigns officer
        self.client.force_authenticate(user=self.dept_admin)
        self.assertEqual(
            self.client.post(
                reverse("complaint-transition", kwargs={"pk": cid}),
                {"target_status": "ACCEPTED", "reason": "Verified urgent leak"},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        assign_res = self.client.post(
            reverse("assignment-list"),
            {"complaint": cid, "officer": self.officer.id, "notes": "Carry valve kit"},
            format="json",
        )
        self.assertEqual(assign_res.status_code, status.HTTP_201_CREATED)
        assignment_id = assign_res.data["id"]

        # Officer receives notification
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.officer, notification_type="OFFICER_ASSIGNED"
            ).exists()
        )

        # 3. Officer starts work and submits resolution
        self.client.force_authenticate(user=self.officer)
        self.assertEqual(
            self.client.patch(
                reverse("assignment-detail", kwargs={"pk": assignment_id}),
                {"action": "START_WORK", "inspection_notes": "Clamp isolated, replacing gasket"},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.patch(
                reverse("assignment-detail", kwargs={"pk": assignment_id}),
                {"action": "SUBMIT_RESOLUTION", "reason": "Replaced damaged flange and tested pressure"},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )

        # 4. Citizen reopens twice -> triggers automatic REOPEN_THRESHOLD escalation
        self.client.force_authenticate(user=self.citizen)
        for idx in range(2):
            reopen_res = self.client.post(
                reverse("complaint-transition", kwargs={"pk": cid}),
                {"target_status": "REOPENED", "reason": f"Leak still visible attempt {idx + 1}"},
                format="json",
            )
            self.assertEqual(reopen_res.status_code, status.HTTP_200_OK)
            if idx == 0:
                self.client.force_authenticate(user=self.officer)
                self.client.post(
                    reverse("complaint-transition", kwargs={"pk": cid}),
                    {"target_status": "IN_PROGRESS", "reason": "Re-inspecting"},
                    format="json",
                )
                self.client.post(
                    reverse("complaint-transition", kwargs={"pk": cid}),
                    {"target_status": "RESOLUTION_SUBMITTED", "reason": "Re-sealed"},
                    format="json",
                )
                self.client.force_authenticate(user=self.citizen)

        self.assertTrue(
            Escalation.objects.filter(
                complaint_id=cid, trigger_type="REOPEN_THRESHOLD"
            ).exists()
        )

        # 5. Simulate SLA breach on another complaint and verify public analytics
        Complaint.objects.filter(pk=cid).update(
            sla_due_at=timezone.now() - timedelta(hours=2),
            created_at=timezone.now() - timedelta(hours=30),
        )
        pub_res = self.client.get(reverse("analytics-public-overview"))
        self.assertEqual(pub_res.status_code, status.HTTP_200_OK)
        self.assertEqual(pub_res.data["summary"]["total_reported"], 1)
        self.assertEqual(pub_res.data["summary"]["overdue"], 1)
        self.assertGreaterEqual(ComplaintStatusHistory.objects.filter(complaint_id=cid).count(), 6)
