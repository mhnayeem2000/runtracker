from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.running.models import RunningActivity, RunningGear


class RunningGearTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("gear-owner", password="long-password-123")
        self.client.force_login(self.user)

    def test_gear_page_lists_all_types_and_tracks_completed_shoe_runs_only(self):
        shoes = RunningGear.objects.create(
            user=self.user, name="Daily trainers", gear_type=RunningGear.SHOES, target_distance_km=700,
        )
        top = RunningGear.objects.create(user=self.user, name="Race tee", gear_type=RunningGear.SHIRT)
        RunningGear.objects.create(user=self.user, name="Trail pants", gear_type=RunningGear.PANTS)
        RunningActivity.objects.create(
            user=self.user, gear=shoes, started_at=timezone.now(), status=RunningActivity.COMPLETED,
            distance_meters=350000,
        )
        RunningActivity.objects.create(
            user=self.user, gear=shoes, started_at=timezone.now(), status=RunningActivity.RECORDING,
            distance_meters=90000,
        )
        other_user = get_user_model().objects.create_user("gear-other", password="long-password-123")
        RunningGear.objects.create(user=other_user, name="Other runner's gear")

        response = self.client.get(reverse("running:gear"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Daily trainers")
        self.assertContains(response, "Race tee")
        self.assertContains(response, "Trail pants")
        self.assertContains(response, "350.0")
        self.assertContains(response, "50%")
        self.assertNotContains(response, "Other runner's gear")
        self.assertNotContains(response, f'aria-label="{top.name} mileage"')
        self.assertContains(response, 'data-bs-target="#gearModal"')
        self.assertNotContains(response, "gear-form-card")

    def test_gear_can_be_added_edited_and_retired(self):
        response = self.client.post(reverse("running:gear"), {
            "name": "Tempo pair", "gear_type": RunningGear.SHOES, "target_distance_km": "650",
        })
        gear = RunningGear.objects.get(user=self.user, name="Tempo pair")
        self.assertRedirects(response, reverse("running:gear"))
        self.assertEqual(gear.target_distance_km, 650)

        response = self.client.post(reverse("running:gear"), {
            "gear_id": str(gear.pk), "name": "Tempo pair v2", "gear_type": RunningGear.SHOES,
            "target_distance_km": "800",
        })
        gear.refresh_from_db()
        self.assertRedirects(response, reverse("running:gear"))
        self.assertEqual(gear.name, "Tempo pair v2")
        self.assertEqual(gear.target_distance_km, 800)

        run = RunningActivity.objects.create(
            user=self.user, gear=gear, started_at=timezone.now(), status=RunningActivity.COMPLETED,
            distance_meters=100000,
        )
        toggle_url = reverse("running:gear_toggle_retired", args=[gear.pk])
        self.client.post(toggle_url)
        gear.refresh_from_db()
        run.refresh_from_db()
        self.assertTrue(gear.is_retired)
        self.assertEqual(run.gear_id, gear.pk)

        self.client.post(toggle_url)
        gear.refresh_from_db()
        self.assertFalse(gear.is_retired)

    def test_non_shoe_gear_has_no_mileage_target_and_cannot_be_assigned_to_a_run(self):
        response = self.client.post(reverse("running:gear"), {
            "name": "Lightweight top", "gear_type": RunningGear.SHIRT, "target_distance_km": "700",
        })
        top = RunningGear.objects.get(user=self.user, name="Lightweight top")
        self.assertRedirects(response, reverse("running:gear"))
        self.assertIsNone(top.target_distance_km)

        activity = RunningActivity.objects.create(
            user=self.user, started_at=timezone.now(), status=RunningActivity.COMPLETED, distance_meters=5000,
        )
        response = self.client.post(reverse("running:update", args=[activity.pk]), {
            "title": "Run", "visibility": "private", "group": "", "gear": str(top.pk),
        })
        activity.refresh_from_db()
        self.assertIsNone(activity.gear_id)

    def test_used_shoes_cannot_be_reclassified_as_clothing(self):
        shoes = RunningGear.objects.create(
            user=self.user, name="Used pair", gear_type=RunningGear.SHOES, target_distance_km=700,
        )
        RunningActivity.objects.create(
            user=self.user, gear=shoes, started_at=timezone.now(), status=RunningActivity.COMPLETED,
            distance_meters=5000,
        )

        response = self.client.post(reverse("running:gear"), {
            "gear_id": str(shoes.pk), "name": shoes.name, "gear_type": RunningGear.SHIRT,
        })

        self.assertEqual(response.status_code, 200)
        shoes.refresh_from_db()
        self.assertEqual(shoes.gear_type, RunningGear.SHOES)

    def test_activity_can_only_be_assigned_to_the_owner_s_shoes(self):
        activity = RunningActivity.objects.create(
            user=self.user, started_at=timezone.now(), status=RunningActivity.COMPLETED, distance_meters=5000,
        )
        own_shoes = RunningGear.objects.create(
            user=self.user, name="Own pair", gear_type=RunningGear.SHOES, target_distance_km=700,
        )
        other_user = get_user_model().objects.create_user("gear-foreign", password="long-password-123")
        foreign_shoes = RunningGear.objects.create(
            user=other_user, name="Foreign pair", gear_type=RunningGear.SHOES, target_distance_km=700,
        )
        update_url = reverse("running:update", args=[activity.pk])

        self.client.post(update_url, {
            "title": "Run", "visibility": "private", "group": "", "gear": str(foreign_shoes.pk),
        })
        activity.refresh_from_db()
        self.assertIsNone(activity.gear_id)

        response = self.client.post(update_url, {
            "title": "Run", "visibility": "private", "group": "", "gear": str(own_shoes.pk),
        })
        activity.refresh_from_db()
        self.assertRedirects(response, reverse("running:detail", args=[activity.pk]))
        self.assertEqual(activity.gear_id, own_shoes.pk)

    def test_delete_is_owner_only_and_preserves_run_record(self):
        gear = RunningGear.objects.create(user=self.user, name="Worn-out pair")
        run = RunningActivity.objects.create(
            user=self.user, gear=gear, started_at=timezone.now(), status=RunningActivity.COMPLETED,
            distance_meters=12000,
        )
        other_user = get_user_model().objects.create_user("gear-delete-other", password="long-password-123")
        foreign_gear = RunningGear.objects.create(user=other_user, name="Not mine")

        forbidden = self.client.post(reverse("running:gear_delete", args=[foreign_gear.pk]))
        self.assertEqual(forbidden.status_code, 404)
        self.assertTrue(RunningGear.objects.filter(pk=foreign_gear.pk).exists())

        response = self.client.post(reverse("running:gear_delete", args=[gear.pk]))

        self.assertRedirects(response, reverse("running:gear"))
        self.assertFalse(RunningGear.objects.filter(pk=gear.pk).exists())
        run.refresh_from_db()
        self.assertIsNone(run.gear_id)
        self.assertTrue(RunningActivity.objects.filter(pk=run.pk).exists())
