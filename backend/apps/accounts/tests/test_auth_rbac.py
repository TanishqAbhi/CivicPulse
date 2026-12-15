from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import OfficerProfile, User, UserProfile
from apps.audit.models import AuditLog
from apps.departments.models import Department


class AuthAndRBACTests(APITestCase):
    def setUp(self):
        self.roads_dept = Department.objects.create(
            name="Roads & Pavements",
            code="ROADS",
            city="Hyderabad",
            contact_email="roads@civicpulse.demo",
        )
        self.water_dept = Department.objects.create(
            name="Water Supply & Pipelines",
            code="WATER",
            city="Hyderabad",
            contact_email="water@civicpulse.demo",
        )
        self.platform_admin = User.objects.create_user(
            email="admin@civicpulse.demo",
            password="StrongPass@123",
            full_name="Platform Admin",
            phone="9876543210",
            role=User.Role.PLATFORM_ADMIN,
            is_staff=True,
        )
        UserProfile.objects.create(
            user=self.platform_admin, city="Hyderabad", locality="Banjara Hills"
        )
        self.dept_admin = User.objects.create_user(
            email="roads.admin@civicpulse.demo",
            password="StrongPass@123",
            full_name="Roads Dept Admin",
            phone="9876543211",
            role=User.Role.DEPT_ADMIN,
        )
        UserProfile.objects.create(
            user=self.dept_admin,
            city="Hyderabad",
            locality="Jubilee Hills",
            managed_department=self.roads_dept,
        )
        self.water_officer = User.objects.create_user(
            email="water.officer@civicpulse.demo",
            password="StrongPass@123",
            full_name="Water Officer",
            phone="9876543212",
            role=User.Role.OFFICER,
        )
        UserProfile.objects.create(
            user=self.water_officer, city="Hyderabad", locality="Madhapur"
        )
        OfficerProfile.objects.create(
            user=self.water_officer,
            department=self.water_dept,
            employee_code="EMP-WAT-01",
            city="Hyderabad",
        )

    def test_citizen_registration_login_profile_and_password_change(self):
        register_url = reverse("auth-register")
        payload = {
            "full_name": "Aarav Sharma",
            "email": "aarav@example.com",
            "phone": "+91 9845012345",
            "password": "CitizenPass@123",
            "confirm_password": "CitizenPass@123",
            "city": "Hyderabad",
            "locality": "Madhapur",
        }
        res = self.client.post(register_url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["user"]["role"], "CITIZEN")
        self.assertEqual(res.data["user"]["phone"], "9845012345")
        self.assertTrue(AuditLog.objects.filter(action="USER_REGISTERED").exists())

        # Verify /auth/me works after registration session login
        me_res = self.client.get(reverse("auth-me"))
        self.assertEqual(me_res.status_code, status.HTTP_200_OK)
        self.assertEqual(me_res.data["email"], "aarav@example.com")

        # Update profile
        patch_res = self.client.patch(
            reverse("citizen-profile"),
            {"locality": "Kondapur", "pincode": "500084"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data["profile"]["locality"], "Kondapur")

        # Change password
        pw_res = self.client.post(
            reverse("auth-change-password"),
            {
                "current_password": "CitizenPass@123",
                "new_password": "NewCitizenPass@456",
                "confirm_password": "NewCitizenPass@456",
            },
            format="json",
        )
        self.assertEqual(pw_res.status_code, status.HTTP_200_OK)

        # Logout and login with new password
        self.assertEqual(
            self.client.post(reverse("auth-logout")).status_code, status.HTTP_200_OK
        )
        self.assertEqual(
            self.client.get(reverse("auth-me")).status_code, status.HTTP_403_FORBIDDEN
        )
        login_res = self.client.post(
            reverse("auth-login"),
            {"email": "aarav@example.com", "password": "NewCitizenPass@456"},
            format="json",
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)

    def test_duplicate_registration_and_suspended_user_blocked(self):
        res = self.client.post(
            reverse("auth-register"),
            {
                "full_name": "Duplicate",
                "email": "admin@civicpulse.demo",
                "phone": "9999988888",
                "password": "Password@123",
                "confirm_password": "Password@123",
                "city": "Pune",
                "locality": "Kothrud",
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # Suspend officer and verify login is blocked
        self.water_officer.account_status = User.AccountStatus.SUSPENDED
        self.water_officer.save()
        login_res = self.client.post(
            reverse("auth-login"),
            {"email": "water.officer@civicpulse.demo", "password": "StrongPass@123"},
            format="json",
        )
        self.assertEqual(login_res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_rbac_restrictions_for_citizen_dept_admin_and_platform_admin(self):
        citizen = User.objects.create_user(
            email="citizen@example.com",
            password="Password@123",
            full_name="Citizen One",
            phone="9123456780",
            role=User.Role.CITIZEN,
        )
        UserProfile.objects.create(user=citizen, city="Hyderabad", locality="Gachibowli")

        # Citizen denied admin & officer endpoints
        self.client.force_authenticate(user=citizen)
        self.assertEqual(
            self.client.get(reverse("admin-user-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(reverse("officer-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Dept admin can create officer only in their own department, cannot modify another dept's officer
        self.client.force_authenticate(user=self.dept_admin)
        create_officer = self.client.post(
            reverse("officer-list"),
            {
                "full_name": "Roads Field Engineer",
                "email": "roads.eng@civicpulse.demo",
                "phone": "9123456781",
                "password": "OfficerPass@123",
                "city": "Hyderabad",
                "employee_code": "EMP-RD-01",
                "designation": "Assistant Engineer",
            },
            format="json",
        )
        self.assertEqual(create_officer.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            create_officer.data["officer_profile"]["department"], self.roads_dept.id
        )

        # Cross-department officer edit forbidden
        cross_res = self.client.patch(
            reverse("officer-detail", kwargs={"pk": self.water_officer.id}),
            {"is_available": False},
            format="json",
        )
        self.assertEqual(cross_res.status_code, status.HTTP_403_FORBIDDEN)

        # Platform admin can list and suspend users
        self.client.force_authenticate(user=self.platform_admin)
        list_res = self.client.get(reverse("admin-user-list"))
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        suspend_res = self.client.patch(
            reverse("admin-user-detail", kwargs={"pk": citizen.id}),
            {"account_status": "SUSPENDED"},
            format="json",
        )
        self.assertEqual(suspend_res.status_code, status.HTTP_200_OK)
        citizen.refresh_from_db()
        self.assertEqual(citizen.account_status, "SUSPENDED")
        self.assertFalse(citizen.is_active)
