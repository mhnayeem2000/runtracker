"""Geospatial helpers and the GPS track processing used by BOTH the server
(authoritative stats) and documented for native clients.

Pure Python, no Django imports, so it is trivially unit-testable.
"""
import math
from dataclasses import dataclass
from typing import Iterable, List, Optional

EARTH_RADIUS_M = 6371008.8


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


@dataclass
class TrackPoint:
    seq: int
    segment: int
    lat: float
    lon: float
    accuracy: float
    t: float  # epoch seconds


@dataclass
class TrackResult:
    accepted: List[TrackPoint]
    distance_m: float
    duration_s: int
    avg_speed: float  # m/s
    max_speed: float  # m/s
    avg_pace: float  # sec per km (0 if no distance)


def process_track(
    points: Iterable[TrackPoint],
    max_accuracy: float = 30.0,
    max_speed: float = 12.0,
    min_move: float = 2.0,
) -> TrackResult:
    """Filter noisy points and compute totals.

    Rules: drop poor accuracy; drop implausible speed jumps; ignore movement
    smaller than min_move (standing drift); never add distance across a segment
    boundary (pause/resume); duration = sum of active segment spans.
    """
    accepted: List[TrackPoint] = []
    last: Optional[TrackPoint] = None
    distance = 0.0
    top_speed = 0.0
    seg_first = {}
    seg_last = {}
    for p in sorted(points, key=lambda x: x.seq):
        if p.accuracy is None or p.accuracy > max_accuracy:
            continue
        if last is None or p.segment != last.segment:
            last = p
            accepted.append(p)
            seg_first.setdefault(p.segment, p.t)
            seg_last[p.segment] = p.t
            continue
        dt = p.t - last.t
        if dt <= 0:
            continue
        d = haversine_m(last.lat, last.lon, p.lat, p.lon)
        v = d / dt
        if v > max_speed:
            continue
        if d < min_move:
            continue
        distance += d
        top_speed = max(top_speed, v)
        accepted.append(p)
        seg_last[p.segment] = p.t
        last = p
    duration = int(round(sum(max(0.0, seg_last[s] - seg_first[s]) for s in seg_first)))
    avg_speed = distance / duration if duration > 0 else 0.0
    avg_pace = (1000.0 / avg_speed) if avg_speed > 0 else 0.0
    return TrackResult(accepted, distance, duration, avg_speed, top_speed, avg_pace)


def trim_privacy_zone(points: List[tuple], meters: float) -> List[tuple]:
    """points: list of (lat, lon, segment). Drops the first and last `meters`
    of the route so start/end (often home) are not revealed to others."""
    if meters <= 0 or len(points) < 2:
        return list(points)
    cum = [0.0]
    for a, b in zip(points, points[1:]):
        cum.append(cum[-1] + haversine_m(a[0], a[1], b[0], b[1]))
    total = cum[-1]
    if total < 2 * meters:
        return []
    return [p for p, c in zip(points, cum) if c >= meters and total - c >= meters]
