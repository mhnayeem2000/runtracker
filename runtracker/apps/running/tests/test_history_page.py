import csv
import io
from datetime import timedelta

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
        self.assertContains(response, 'aria-label="Monthly run calendar"')
        self.assertContains(response, f'href="{reverse("running:export_csv")}"')

    def test_csv_export_is_private_filtered_and_safe_for_spreadsheet_titles(self):
        user = get_user_model().objects.create_user("csv-owner", password="long-password-123")
        today = timezone.localtime().replace(hour=12, minute=0, second=0, microsecond=0)
        RunningActivity.objects.create(
            user=user, title="=2+2", started_at=today, distance_meters=5234,
            duration_seconds=1800, average_speed=2.91, average_pace=343,
            status=RunningActivity.COMPLETED,
        )
        RunningActivity.objects.create(
            user=user, title="Earlier run", started_at=today - timedelta(days=1), distance_meters=8000,
            duration_seconds=2400, average_speed=3.33, average_pace=300,
            status=RunningActivity.COMPLETED,
        )
        RunningActivity.objects.create(
            user=user, title="In progress", started_at=today, status=RunningActivity.RECORDING,
        )
        another_user = get_user_model().objects.create_user("csv-other", password="long-password-123")
        RunningActivity.objects.create(
            user=another_user, title="Private to another user", started_at=today, distance_meters=9000,
            duration_seconds=2700, average_speed=3.33, average_pace=300,
            status=RunningActivity.COMPLETED,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("running:export_csv"), {
            "date_from": today.date().isoformat(), "date_to": today.date().isoformat(),
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("runtracker-history.csv", response["Content-Disposition"])
        self.assertEqual(response["Cache-Control"], "private, no-store")
        rows = list(csv.reader(io.StringIO(b"".join(response.streaming_content).decode("utf-8-sig"))))
        self.assertEqual(rows[0][0:2], ["started_at_local", "title"])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][1], "'=2+2")
        self.assertEqual(rows[1][2:4], ["5234.0", "5.234"])

    def test_csv_export_rejects_invalid_date_filters(self):
        user = get_user_model().objects.create_user("csv-invalid", password="long-password-123")
        self.client.force_login(user)

        response = self.client.get(reverse("running:export_csv"), {"date_from": "not-a-date"})

        self.assertEqual(response.status_code, 400)

    def test_calendar_summarizes_month_and_filters_by_selected_day(self):
        user = get_user_model().objects.create_user("calendar", password="long-password-123")
        today = timezone.localdate()
        RunningActivity.objects.create(
            user=user, title="Today run", started_at=timezone.now(), distance_meters=5000,
            duration_seconds=1800, average_speed=2.78, average_pace=360, status=RunningActivity.COMPLETED,
        )
        RunningActivity.objects.create(
            user=user, title="Previous month run", started_at=timezone.now() - timedelta(days=today.day),
            distance_meters=12000, duration_seconds=3600, average_speed=3.33, average_pace=300,
            status=RunningActivity.COMPLETED,
        )
        another_user = get_user_model().objects.create_user("calendar-other", password="long-password-123")
        RunningActivity.objects.create(
            user=another_user, title="Other user's run", started_at=timezone.now(), distance_meters=10000,
            duration_seconds=3600, average_speed=2.78, average_pace=360, status=RunningActivity.COMPLETED,
        )
        self.client.force_login(user)
        month_key = today.strftime("%Y-%m")

        response = self.client.get(reverse("running:list"), {"month": month_key})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, today.strftime("%B %Y"))
        previous_month = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
        self.assertContains(response, f'href="?month={previous_month}"')
        self.assertContains(
            response,
            f'href="?month={month_key}&amp;date_from={today.isoformat()}&amp;date_to={today.isoformat()}"',
        )
        self.assertContains(
            response,
            f'aria-label="{today.strftime("%A")}, {today.day} {today.strftime("%B")}: 5.0 km, 1 run"',
        )
        self.assertContains(response, "Previous month run")
        self.assertNotContains(response, "Other user's run")

        filtered = self.client.get(reverse("running:list"), {
            "month": month_key, "date_from": today.isoformat(), "date_to": today.isoformat(),
        })

        self.assertContains(filtered, "Today run")
        self.assertNotContains(filtered, "Previous month run")
