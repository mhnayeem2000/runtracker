import json
import re

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase


class TrackerPageTests(TestCase):
    def test_tracker_page_embeds_valid_config_json(self):
        user = get_user_model().objects.create_user("tracker", password="long-password-123")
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
        self.assertContains(response, 'id="gps-guidance"')
