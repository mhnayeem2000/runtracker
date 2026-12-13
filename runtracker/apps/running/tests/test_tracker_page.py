import json
import re

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase


class TrackerPageTests(TestCase):
    def test_tracker_page_embeds_valid_config_json(self):
        user = get_user_model().objects.create_user("tracker", password="long-password-123")
        user.profile.height_cm = 168
        user.profile.weight_kg = "61.5"
        user.profile.save()
        self.client.force_login(user)

        response = self.client.get("/run/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Referrer-Policy"], "strict-origin-when-cross-origin")
        match = re.search(
            rb'<script id="tracker-config" type="application/json">(.*?)</script>',
            response.content,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        config = json.loads(match.group(1))
        self.assertIsNone(config["active"])
        self.assertEqual(config["api"], "/api/v1/")
        self.assertEqual(config["gpsMaxAccuracy"], settings.GPS_MAX_ACCURACY_M)
        self.assertEqual(config["heightCm"], 168)
        self.assertEqual(config["weightKg"], 61.5)
        self.assertNotContains(response, "gps-guidance")
        self.assertNotContains(response, "Lat/Lng")
        self.assertNotContains(response, "Precise Location")
        self.assertNotContains(response, "Keep this page visible")
        self.assertContains(response, 'id="btn-sync"')
        self.assertContains(response, 'id="t-calories"')
        self.assertContains(response, 'id="t-steps"')
        self.assertNotContains(response, "SPEEDX RUN TRACKER")
        self.assertNotContains(response, "Make every run count")
        self.assertNotContains(response, "tracker-heading-mark")
        self.assertContains(response, 'class="tracker-layout"')
        self.assertContains(response, 'id="tracker-map-state"')

    def test_tracker_config_uses_null_for_unset_measurements(self):
        user = get_user_model().objects.create_user("tracker-empty", password="long-password-123")
        self.client.force_login(user)
        response = self.client.get("/run/")
        match = re.search(
            rb'<script id="tracker-config" type="application/json">(.*?)</script>',
            response.content,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        config = json.loads(match.group(1))
        self.assertIsNone(config["heightCm"])
        self.assertIsNone(config["weightKg"])
