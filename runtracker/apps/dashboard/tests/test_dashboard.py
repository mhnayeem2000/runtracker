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

    def test_weekly_goal_counts_only_completed_runs_in_current_week(self):
        user = User.objects.create_user("goal-runner", password="long-password-123")
        now = timezone.localtime()
        week_start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=now.weekday())
        RunningActivity.objects.create(
            user=user, started_at=now, status=RunningActivity.COMPLETED, distance_meters=2500,
        )
        RunningActivity.objects.create(
            user=user, started_at=week_start - timedelta(seconds=1),
            status=RunningActivity.COMPLETED, distance_meters=9000,
        )
        RunningActivity.objects.create(
            user=user, started_at=now, status=RunningActivity.RECORDING, distance_meters=5000,
        )

        progress = selectors.weekly_goal_progress(user)

        self.assertEqual(progress["distance_km"], 2.5)
        self.assertEqual(progress["target_km"], 10)
        self.assertEqual(progress["remaining_km"], 7.5)
        self.assertEqual(progress["progress_percent"], 25)
        self.assertFalse(progress["completed"])

    def test_weekly_goal_caps_progress_when_goal_is_exceeded(self):
        user = User.objects.create_user("goal-finisher", password="long-password-123")
        user.profile.weekly_goal_km = 10
        user.profile.save(update_fields=["weekly_goal_km"])
        RunningActivity.objects.create(
            user=user, started_at=timezone.now(), status=RunningActivity.COMPLETED, distance_meters=12500,
        )

        progress = selectors.weekly_goal_progress(user)

        self.assertTrue(progress["completed"])
        self.assertEqual(progress["progress_percent"], 100)
        self.assertEqual(progress["remaining_km"], 0)

    def test_running_streak_counts_distinct_local_days_and_excludes_incomplete_or_future_runs(self):
        user = User.objects.create_user("streak-runner", password="long-password-123")
        today = timezone.localtime().replace(hour=12, minute=0, second=0, microsecond=0)
        for started_at in (today, today - timedelta(hours=1), today - timedelta(days=1),
                           today - timedelta(days=3)):
            RunningActivity.objects.create(
                user=user, started_at=started_at, status=RunningActivity.COMPLETED, distance_meters=5000,
            )
        RunningActivity.objects.create(
            user=user, started_at=today - timedelta(hours=2), status=RunningActivity.RECORDING, distance_meters=1000,
        )
        RunningActivity.objects.create(
            user=user, started_at=today + timedelta(days=1), status=RunningActivity.COMPLETED, distance_meters=5000,
        )

        streak = selectors.running_streak(user)

        self.assertEqual(streak, {"current_days": 2, "longest_days": 2, "ran_today": True})

    def test_running_streak_allows_yesterday_as_current_until_today_ends(self):
        user = User.objects.create_user("streak-yesterday", password="long-password-123")
        yesterday = timezone.localtime().replace(hour=12, minute=0, second=0, microsecond=0) - timedelta(days=1)
        RunningActivity.objects.create(
            user=user, started_at=yesterday, status=RunningActivity.COMPLETED, distance_meters=5000,
        )

        streak = selectors.running_streak(user)

        self.assertEqual(streak, {"current_days": 1, "longest_days": 1, "ran_today": False})

    def test_home_renders(self):
        self.client.force_login(self.u)
        self.u.profile.profile_picture = "avatars/dashboard-test.png"
        self.u.profile.save(update_fields=["profile_picture"])
        response = self.client.get(reverse("dashboard:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<html lang="en" class="is-loading">')
        self.assertContains(response, 'id="page-loader"')
        self.assertContains(response, 'src="/media/web/loader1.gif"')
        self.assertNotContains(response, "page-loader__skeleton")
        self.assertContains(response, 'rel="manifest"')
        self.assertContains(response, 'id="install-app"')
        self.assertContains(response, 'class="pwa-launch__content"')
        self.assertContains(response, 'window.matchMedia("(display-mode: standalone)")')
        self.assertContains(response, 'sessionStorage.getItem("speedx-launch-shown")')
        self.assertContains(response, "/static/images/speedx-wordmark.webp")
        self.assertContains(response, 'id="sidebar-toggle"')
        self.assertContains(response, "data-no-loader")
        self.assertContains(response, 'window.localStorage.getItem("speedx-sidebar-collapsed")')
        self.assertContains(response, 'aria-controls="app-sidebar"')
        self.assertContains(response, 'class="brand-mark"', count=1)
        self.assertContains(response, 'class="nav-link-text"', count=9)
        self.assertContains(response, 'src="/media/avatars/dashboard-test.png"', count=2)
        self.assertNotContains(response, "YOUR RUNNING SPACE")
        self.assertNotContains(response, "YOUR RUNNING COMPANION")
        self.assertNotContains(response, "YOUR PROGRESS")
        self.assertNotContains(response, "Running rhythm")
        self.assertContains(response, "dashboard-page")
        self.assertContains(response, 'class="run-hero scroll-reveal" data-reveal')
        self.assertContains(response, 'aria-label="Weekly running goal progress"')
        self.assertContains(response, "Weekly distance goal")
        self.assertContains(response, 'aria-label="Running streak"')

    def test_platform_admin_requires_superuser(self):
        self.client.force_login(self.u)
        self.assertNotEqual(self.client.get(reverse("dashboard:platform")).status_code, 200)
        self.u.is_superuser = True
        self.u.save()
        self.assertEqual(self.client.get(reverse("dashboard:platform")).status_code, 200)
