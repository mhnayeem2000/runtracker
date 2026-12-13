from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.running.models import RunningActivity


class ActivityHistoryPageTests(TestCase):
    def test_runs_render_as_cards_with_date_filters(self):
        user = get_user_model().objects.create_user("history", password="long-password-123")
        RunningActivity.objects.create(
            user=user,
            title="Morning run",
            started_at=timezone.now(),
            distance_meters=5000,
            duration_seconds=1800,
            average_speed=2.78,
            average_pace=360,
            status=RunningActivity.COMPLETED,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("running:list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="history-hero scroll-reveal"')
        self.assertContains(response, 'name="date_from"')
        self.assertContains(response, 'name="date_to"')
        self.assertContains(response, 'class="history-activity-card scroll-reveal')
        self.assertContains(response, "Morning run")
        self.assertContains(response, "Only me")
