# Architecture summary

* **Layers**: views/DRF views (HTTP only) → `services.py` (writes + rules) → models; `selectors.py` (reads + permissions).
* **One ingestion pipeline**: web tracker and native apps both call `POST /api/v1/activities/{id}/points/`.
* **Server authoritative**: totals are recomputed by `apps/core/geo.process_track` at finish.
* **Privacy**: `apps/running/selectors.visible_activities_for` is the single visibility gate; non-members get 404.
* **Roles**: Super Admin = `is_superuser`; Group Admin = `GroupMembership.role == "admin"` (scoped per group); user = default.
* **Models beyond the original spec**: `GroupInvitation`, `GroupCompetition`, `GPSPoint.seq/segment`,
  `RunningActivity.current_segment`, UUID activity ids, profile privacy-zone fields.
* **PostGIS-ready**: coordinates are plain floats today; add a `PointField` + GiST index later without changing the API.

See the README for the folder layout and commands.
