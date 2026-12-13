"""The most important suite: nobody may ever see GPS data they are not allowed to."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.groups import services as gsvc
from apps.groups.models import GroupMembership
from apps.gps_tracking.models import GPSPoint
from apps.running.models import RunningActivity
from apps.running.selectors import visible_activities_for

User = get_user_model()


def mk(name):
    return User.objects.create_user(name, f"{name}@x.com", "pw-long-enough-1")


def add_points(activity, n=60):
    t0 = timezone.now() - timedelta(minutes=30)
    GPSPoint.objects.bulk_create([
        GPSPoint(activity=activity, seq=i, segment=0, latitude=23.80 + i * 0.0002, longitude=90.40,
                 accuracy=5, recorded_at=t0 + timedelta(seconds=3 * i)) for i in range(n)])


class VisibilityTests(TestCase):
    def setUp(self):
        self.owner, self.friend, self.stranger = mk("owner"), mk("friend"), mk("stranger")
        self.group = gsvc.create_group(self.owner, "Family")
        GroupMembership.objects.create(group=self.group, user=self.friend)
        self.other_group = gsvc.create_group(self.stranger, "Others")
        self.run = RunningActivity.objects.create(
            user=self.owner, group=self.group, started_at=timezone.now(), status="completed",
            visibility="group", distance_meters=1000)
        add_points(self.run)
        self.api = APIClient()

    def ids(self, user):
        return set(visible_activities_for(user).values_list("id", flat=True))

    def test_owner_and_group_member_see_it(self):
        self.assertIn(self.run.id, self.ids(self.owner))
        self.assertIn(self.run.id, self.ids(self.friend))

    def test_stranger_does_not(self):
        self.assertNotIn(self.run.id, self.ids(self.stranger))

    def test_private_is_private_even_in_group(self):
        self.run.visibility = "private"
        self.run.save()
        self.assertNotIn(self.run.id, self.ids(self.friend))

    def test_removed_member_loses_access(self):
        GroupMembership.objects.filter(user=self.friend).update(status="removed")
        self.assertNotIn(self.run.id, self.ids(self.friend))

    def test_removed_owner_hides_shared_runs(self):
        GroupMembership.objects.filter(user=self.owner).update(status="removed")
        self.assertNotIn(self.run.id, self.ids(self.friend))

    def test_in_progress_run_not_shared(self):
        self.run.status = "recording"
        self.run.save()
        self.assertNotIn(self.run.id, self.ids(self.friend))

    def test_group_admin_cannot_see_private_runs(self):
        self.run.visibility = "private"
        self.run.save()
        GroupMembership.objects.filter(user=self.friend).update(role="admin")
        self.assertNotIn(self.run.id, self.ids(self.friend))

    def test_route_api_404_for_stranger_200_for_friend(self):
        url = f"/api/v1/activities/{self.run.id}/route/"
        self.api.force_authenticate(self.stranger)
        self.assertEqual(self.api.get(url).status_code, 404)
        self.api.force_authenticate(self.friend)
        r = self.api.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertIn("segments", r.json())
        self.assertIn("fastest_point", r.json())

    def test_route_fastest_point_is_part_of_visible_route(self):
        self.api.force_authenticate(self.owner)
        data = self.api.get(f"/api/v1/activities/{self.run.id}/route/").json()
        peak = data["fastest_point"]
        self.assertIsNotNone(peak)
        self.assertGreater(peak["speed_mps"], 0)
        self.assertTrue(any([peak["lat"], peak["lon"]] == point
                            for segment in data["segments"] for point in segment))

    def test_privacy_zone_trims_for_others_not_owner(self):
        url = f"/api/v1/activities/{self.run.id}/route/"
        self.api.force_authenticate(self.owner)
        own = sum(len(s) for s in self.api.get(url).json()["segments"])
        self.api.force_authenticate(self.friend)
        visible_route = self.api.get(url).json()
        other = sum(len(s) for s in visible_route["segments"])
        self.assertLess(other, own)
        peak = visible_route["fastest_point"]
        if peak:
            self.assertTrue(any([peak["lat"], peak["lon"]] == point
                                for segment in visible_route["segments"] for point in segment))

    def test_others_cannot_modify_or_delete_or_post_points(self):
        self.api.force_authenticate(self.friend)
        self.assertEqual(self.api.delete(f"/api/v1/activities/{self.run.id}/").status_code, 404)
        self.assertEqual(self.api.patch(f"/api/v1/activities/{self.run.id}/", {"title": "x"}, format="json").status_code, 404)
        self.assertEqual(self.api.post(f"/api/v1/activities/{self.run.id}/points/", {"points": []}, format="json").status_code, 404)

    def test_gpx_export_owner_only(self):
        self.client.force_login(self.friend)
        self.assertEqual(self.client.get(f"/run/activities/{self.run.id}/export.gpx").status_code, 404)
        self.client.force_login(self.owner)
        response = self.client.get(f"/run/activities/{self.run.id}/export.gpx")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content.count(b"<trkpt "), 60)

    def test_gpx_export_omits_low_accuracy_points(self):
        GPSPoint.objects.create(
            activity=self.run, seq=60, segment=0, latitude=23.82, longitude=90.40,
            accuracy=500, recorded_at=timezone.now() - timedelta(minutes=1))
        self.client.force_login(self.owner)
        response = self.client.get(f"/run/activities/{self.run.id}/export.gpx")
        self.assertEqual(response.content.count(b"<trkpt "), 60)

    def test_detail_page_404_for_stranger(self):
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.get(f"/run/activities/{self.run.id}/").status_code, 404)

    def test_owner_detail_estimates_use_profile_height_and_weight(self):
        self.owner.profile.height_cm = 170
        self.owner.profile.weight_kg = "70.0"
        self.owner.profile.save()
        self.run.distance_meters = 1500
        self.run.save()
        self.client.force_login(self.owner)
        response = self.client.get(f"/run/activities/{self.run.id}/")
        self.assertContains(response, "105")
        self.assertContains(response, "1357")

    def test_cannot_share_to_foreign_group_via_api(self):
        self.api.force_authenticate(self.owner)
        r = self.api.patch(f"/api/v1/activities/{self.run.id}/",
                           {"group": self.other_group.id, "visibility": "group"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_group_pages_404_for_non_members(self):
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.get(f"/groups/{self.group.id}/").status_code, 404)
        self.assertEqual(self.api_get(self.stranger, f"/api/v1/groups/{self.group.id}/leaderboard/"), 404)

    def api_get(self, user, url):
        c = APIClient()
        c.force_authenticate(user)
        return c.get(url).status_code
