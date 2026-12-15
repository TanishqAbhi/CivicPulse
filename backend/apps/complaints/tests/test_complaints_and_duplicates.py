import io
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserProfile
from apps.complaints.models import Complaint
from apps.departments.models import Department, DepartmentCategory


def make_test_image(name="pothole.png"):
    buf = io.BytesIO()
    img = Image.new("RGB", (64, 64), color=(20, 60, 120))
    img.save(buf, format="PNG")
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type="image/png")


class ComplaintAndDuplicateTests(APITestCase):
    def setUp(self):
        self.dept = Department.objects.create(
            name="Roads & Pavements", code="ROADS", city="Hyderabad"
        )
        self.category = DepartmentCategory.objects.create(
            name="Road and pothole problems",
            slug="road-and-pothole-problems",
            code="CAT_ROADS",
            default_department=self.dept,
            display_order=1,
        )
        self.citizen1 = User.objects.create_user(
            email="citizen1@example.com",
            password="Password@123",
            full_name="Citizen One",
            phone="9876500001",
            role=User.Role.CITIZEN,
        )
        UserProfile.objects.create(user=self.citizen1, city="Hyderabad", locality="Madhapur")

        self.citizen2 = User.objects.create_user(
            email="citizen2@example.com",
            password="Password@123",
            full_name="Citizen Two",
            phone="9876500002",
            role=User.Role.CITIZEN,
        )
        UserProfile.objects.create(user=self.citizen2, city="Hyderabad", locality="Madhapur")

        self.staff = User.objects.create_user(
            email="staff@example.com",
            password="Password@123",
            full_name="Roads Dept Admin",
            phone="9876500003",
            role=User.Role.DEPT_ADMIN,
        )
        UserProfile.objects.create(
            user=self.staff,
            city="Hyderabad",
            locality="Madhapur",
            managed_department=self.dept,
        )

    def test_create_complaint_with_photo_atomic_ref_and_duplicate_detection(self):
        self.client.force_authenticate(user=self.citizen1)
        image_file = make_test_image()
        res = self.client.post(
            reverse("complaint-list"),
            {
                "title": "Deep pothole near Madhapur Metro Pillar 14",
                "description": "Large water-filled pothole causing traffic congestion and two-wheeler skids.",
                "category": self.category.id,
                "city": "Hyderabad",
                "locality": "Madhapur",
                "address_description": "Opposite Pillar 14, Hitech City Main Road",
                "latitude": "17.448294",
                "longitude": "78.391487",
                "priority": "HIGH",
                "photos": image_file,
            },
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        ref = res.data["reference_number"]
        self.assertRegex(ref, r"^CPI-HYD-\d{4}-000001$")
        self.assertEqual(len(res.data["attachments"]), 1)
        self.assertIsNotNone(res.data["sla_due_at"])
        complaint_id = res.data["id"]

        # Duplicate check by citizen2 should suggest the existing complaint
        self.client.force_authenticate(user=self.citizen2)
        dup_res = self.client.post(
            reverse("complaint-duplicate-check"),
            {
                "category": self.category.id,
                "city": "Hyderabad",
                "locality": "Madhapur",
                "title": "Severe pothole near Madhapur Metro Pillar",
                "latitude": "17.448500",
                "longitude": "78.391600",
            },
            format="json",
        )
        self.assertEqual(dup_res.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(dup_res.data["count"], 1)
        self.assertEqual(dup_res.data["matches"][0]["id"], complaint_id)

        # Citizen2 follows/supports existing issue instead of duplicating
        sup_res = self.client.post(reverse("complaint-support", kwargs={"pk": complaint_id}))
        self.assertEqual(sup_res.status_code, status.HTTP_200_OK)
        self.assertTrue(sup_res.data["supported"])
        self.assertEqual(sup_res.data["support_count"], 2)

    def test_spoofed_image_rejected_and_internal_notes_hidden_from_public(self):
        self.client.force_authenticate(user=self.citizen1)
        fake_png = SimpleUploadedFile("fake.png", b"not-an-image", content_type="image/png")
        bad_res = self.client.post(
            reverse("complaint-list"),
            {
                "title": "Broken culvert cover in Kondapur",
                "description": "Concrete slab over roadside drain is cracked and unsafe for pedestrians.",
                "category": self.category.id,
                "city": "Hyderabad",
                "locality": "Kondapur",
                "address_description": "Near Botanical Garden gate",
                "priority": "MEDIUM",
                "photos": fake_png,
            },
            format="multipart",
        )
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid complaint created
        good_res = self.client.post(
            reverse("complaint-list"),
            {
                "title": "Broken culvert cover in Kondapur",
                "description": "Concrete slab over roadside drain is cracked and unsafe for pedestrians.",
                "category": self.category.id,
                "city": "Hyderabad",
                "locality": "Kondapur",
                "address_description": "Near Botanical Garden gate",
                "priority": "MEDIUM",
            },
            format="json",
        )
        self.assertEqual(good_res.status_code, status.HTTP_201_CREATED)
        cid = good_res.data["id"]

        # Staff adds internal note
        self.client.force_authenticate(user=self.staff)
        note_res = self.client.post(
            reverse("complaint-comments", kwargs={"pk": cid}),
            {"body": "Internal crew dispatch planned for tomorrow 7am.", "is_internal_note": True},
            format="json",
        )
        self.assertEqual(note_res.status_code, status.HTTP_201_CREATED)

        # Public/anonymous visitor must not see internal note or reporter name
        self.client.force_authenticate(user=None)
        detail = self.client.get(reverse("complaint-detail", kwargs={"pk": cid}))
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(detail.data["reporter_name"], "Verified Citizen")
        self.assertEqual(len(detail.data["comments"]), 0)
