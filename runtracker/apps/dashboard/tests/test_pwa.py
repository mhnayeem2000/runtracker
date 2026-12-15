from django.test import SimpleTestCase
from django.urls import reverse


class PWATests(SimpleTestCase):
    def test_manifest_has_the_pwa_content_type(self):
        response = self.client.get(reverse("web_manifest"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/manifest+json")
        self.assertEqual(response["Cache-Control"], "no-cache")

    def test_service_worker_allows_root_scope(self):
        response = self.client.get(reverse("service_worker"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/javascript")
        self.assertEqual(response["Service-Worker-Allowed"], "/")
        self.assertEqual(response["Cache-Control"], "no-cache")
        self.assertContains(response, 'speedx-shell-v4')
