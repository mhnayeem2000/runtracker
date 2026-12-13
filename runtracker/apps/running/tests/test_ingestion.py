from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.gps_tracking.models import GPSPoint
from apps.running.models import RunningActivity

User = get_user_model()


def batch(start_seq, n, segment=0, t0=None):
    t0 = t0 or timezone.now() - timedelta(minutes=10)
    return [{"seq": start_seq + i, "segment": segment, "latitude": 23.8 + (start_seq + i) * 0.0001,
             "longitude": 90.4, "accuracy": 6, "recorded_at": (t0 + timedelta(seconds=3 * (start_seq + i))).isoformat()}
            for i in range(n)]


class IngestionFlowTests(TestCase):
    def setUp(self):
        self.u = User.objects.create_user("r", "r@x.com", "pw-long-enough-1")
        self.c = APIClient()
        self.c.force_authenticate(self.u)

    def start(self):
        r = self.c.post("/api/v1/activities/", {"title": "Morning"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["id"]

    def test_full_flow_and_idempotency(self):
        aid = self.start()
        b = batch(0, 20)
        r1 = self.c.post(f"/api/v1/activities/{aid}/points/", {"points": b}, format="json")
        self.assertEqual(r1.status_code, 200)
        r2 = self.c.post(f"/api/v1/activities/{aid}/points/", {"points": b}, format="json")  # retry
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(GPSPoint.objects.filter(activity_id=aid).count(), 20)
        done = self.c.post(f"/api/v1/activities/{aid}/finish/")
        self.assertEqual(done.status_code, 200)
        d = done.json()
        self.assertEqual(d["status"], "completed")
        self.assertGreater(d["distance_meters"], 150)
        self.assertGreater(d["duration_seconds"], 0)

    def test_only_one_active_run(self):
        self.start()
        r = self.c.post("/api/v1/activities/", {"title": "Again"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_pause_resume_increments_segment(self):
        aid = self.start()
        self.assertEqual(self.c.post(f"/api/v1/activities/{aid}/pause/").json()["status"], "paused")
        self.assertEqual(self.c.post(f"/api/v1/activities/{aid}/resume/").json()["current_segment"], 1)

    def test_validation(self):
        aid = self.start()
        bad = batch(0, 1)
        bad[0]["latitude"] = 123
        self.assertEqual(self.c.post(f"/api/v1/activities/{aid}/points/", {"points": bad}, format="json").status_code, 400)
        fut = batch(0, 1)
        fut[0]["recorded_at"] = (timezone.now() + timedelta(days=2)).isoformat()
        self.assertEqual(self.c.post(f"/api/v1/activities/{aid}/points/", {"points": fut}, format="json").status_code, 400)
        self.assertEqual(self.c.post(f"/api/v1/activities/{aid}/points/", {"points": batch(0, 501)}, format="json").status_code, 400)

    def test_late_sync_after_finish_recomputes(self):
        aid = self.start()
        self.c.post(f"/api/v1/activities/{aid}/points/", {"points": batch(0, 10)}, format="json")
        first = self.c.post(f"/api/v1/activities/{aid}/finish/").json()["distance_meters"]
        self.c.post(f"/api/v1/activities/{aid}/points/", {"points": batch(10, 10)}, format="json")
        again = self.c.get(f"/api/v1/activities/{aid}/").json()["distance_meters"]
        self.assertGreater(again, first)

    def test_suspended_user_rejected(self):
        self.u.is_active = False
        self.u.save()
        c = APIClient()
        r = c.post("/api/v1/auth/token/", {"username": "r", "password": "pw-long-enough-1"}, format="json")
        self.assertEqual(r.status_code, 401)
