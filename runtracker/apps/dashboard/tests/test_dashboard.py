from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.dashboard import selectors
from apps.running.models import RunningActivity

User = get_user_model()


class DashboardTests(TestCase):
    def setUp(self):
        self.u = User.objects.create_user("a", "a@x.com", "pw-long-enough-1")
        now = timezone.now()
        for i, (d, s) in enumerate([(5000, 1500), (10000, 3000)]):
            RunningActivity.objects.create(
                user=self.u, started_at=now - timedelta(days=i), status="completed", distance_meters=d,
                duration_seconds=s, average_speed=d / s, max_speed=4, average_pace=s / (d / 1000))

    def test_summary(self):
        s = selectors.summary(self.u)
        self.assertEqual(s["runs"], 2)
        self.assertEqual(s["distance_m"], 15000)
        self.assertAlmostEqual(s["avg_pace"], 4500 / 15, places=3)

    def test_series_lengths(self):
        self.assertEqual(len(selectors.weekly_series(self.u)["values"]), 8)
        self.assertEqual(len(selectors.monthly_series(self.u)["values"]), 12)
        self.assertAlmostEqual(sum(selectors.weekly_series(self.u)["values"]), 15.0, places=1)

    def test_records(self):
        r = selectors.personal_records(self.u)
        self.assertEqual(r["longest"].distance_meters, 10000)

    def test_home_renders(self):
        self.client.force_login(self.u)
        self.u.profile.profile_picture = "avatars/dashboard-test.png"
        self.u.profile.save(update_fields=["profile_picture"])
        response = self.client.get(reverse("dashboard:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<html lang="en" class="is-loading">')
        self.assertContains(response, 'id="page-loader"')
        self.assertContains(response, 'src="/media/web/loader1.gif"')
        self.assertContains(response, 'class="page-loader__cards"')
        self.assertContains(response, 'rel="manifest"')
        self.assertContains(response, 'id="install-app"')
        self.assertContains(response, "/static/images/speedx-wordmark.webp")
        self.assertContains(response, 'src="/media/avatars/dashboard-test.png"', count=2)
        self.assertNotContains(response, "YOUR RUNNING SPACE")
        self.assertNotContains(response, "YOUR RUNNING COMPANION")
        self.assertNotContains(response, "YOUR PROGRESS")
        self.assertNotContains(response, "Running rhythm")
        self.assertContains(response, "dashboard-page")
        self.assertContains(response, 'class="run-hero scroll-reveal" data-reveal')

    def test_platform_admin_requires_superuser(self):
        self.client.force_login(self.u)
        self.assertNotEqual(self.client.get(reverse("dashboard:platform")).status_code, 200)
        self.u.is_superuser = True
        self.u.save()
        self.assertEqual(self.client.get(reverse("dashboard:platform")).status_code, 200)
