from django.test import SimpleTestCase

from apps.core import geo, polyline


def pt(seq, lat, lon, t, seg=0, acc=5.0):
    return geo.TrackPoint(seq, seg, lat, lon, acc, t)


class HaversineTests(SimpleTestCase):
    def test_zero(self):
        self.assertEqual(geo.haversine_m(23.8, 90.4, 23.8, 90.4), 0)

    def test_one_degree_latitude(self):
        self.assertAlmostEqual(geo.haversine_m(0, 0, 1, 0), 111195, delta=100)


class ProcessTrackTests(SimpleTestCase):
    def test_straight_run(self):
        # ~11.1 m per 0.0001 deg lat, every 4 s => ~2.8 m/s
        pts = [pt(i, 23.0 + i * 0.0001, 90.0, i * 4) for i in range(11)]
        r = geo.process_track(pts)
        self.assertAlmostEqual(r.distance_m, 111.2, delta=1)
        self.assertEqual(r.duration_s, 40)
        self.assertGreater(r.avg_pace, 0)

    def test_poor_accuracy_dropped(self):
        pts = [pt(0, 23.0, 90.0, 0), pt(1, 23.01, 90.0, 4, acc=80), pt(2, 23.0001, 90.0, 8)]
        r = geo.process_track(pts)
        self.assertEqual(len(r.accepted), 2)
        self.assertLess(r.distance_m, 20)

    def test_teleport_dropped(self):
        pts = [pt(0, 23.0, 90.0, 0), pt(1, 23.5, 90.0, 3), pt(2, 23.0001, 90.0, 6)]
        r = geo.process_track(pts)
        self.assertLess(r.distance_m, 20)

    def test_pause_gap_not_counted(self):
        pts = [pt(0, 23.0, 90.0, 0), pt(1, 23.0001, 90.0, 4),
               pt(2, 23.02, 90.0, 600, seg=1), pt(3, 23.0201, 90.0, 604, seg=1)]
        r = geo.process_track(pts)
        self.assertLess(r.distance_m, 30)  # the ~2 km jump across the pause is ignored
        self.assertEqual(r.duration_s, 8)  # pause time excluded

    def test_standing_drift_ignored(self):
        pts = [pt(i, 23.0 + (i % 2) * 0.000005, 90.0, i * 3) for i in range(10)]
        self.assertEqual(geo.process_track(pts).distance_m, 0)

    def test_privacy_trim(self):
        pts = [(23.0 + i * 0.0001, 90.0, 0) for i in range(100)]  # ~1.1 km
        trimmed = geo.trim_privacy_zone(pts, 200)
        self.assertLess(len(trimmed), len(pts))
        self.assertEqual(geo.trim_privacy_zone(pts[:5], 200), [])


class PolylineTests(SimpleTestCase):
    def test_known_vector(self):
        # Google's documented example
        pts = [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)]
        self.assertEqual(polyline.encode(pts), "_p~iF~ps|U_ulLnnqC_mqNvxq`@")

    def test_roundtrip(self):
        pts = [(23.81234, 90.41234), (23.81334, 90.41434)]
        for a, b in zip(polyline.decode(polyline.encode(pts)), pts):
            self.assertAlmostEqual(a[0], b[0], places=5)
            self.assertAlmostEqual(a[1], b[1], places=5)
