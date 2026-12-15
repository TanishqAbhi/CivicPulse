from django.test import TestCase
from django.urls import reverse


class RootAndHealthEndpointTests(TestCase):
    def test_root_endpoint_returns_service_metadata(self):
        response = self.client.get(reverse("root-overview"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "application": "CivicPulse India",
                "status": "running",
                "api_base_url": "/api/v1/",
                "health_endpoint": "/api/v1/health/",
            },
        )

    def test_health_endpoint_remains_unchanged(self):
        response = self.client.get(reverse("health-check"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "service": "civicpulse-india-api"})
