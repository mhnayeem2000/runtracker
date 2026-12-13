# Native iOS (and Android) integration

## Why a native app
Safari/PWA JavaScript cannot reliably track location after the page is backgrounded, the screen locks, or Safari is
terminated. The web tracker restarts GPS when the page becomes visible and can restore an active run after reload, but
the browser or operating system may still suspend location updates while backgrounded. Reliable background tracking on
iPhone requires **Core Location** in a native app:

* Add the capability *Background Modes → Location updates*.
* `Info.plist`: `NSLocationWhenInUseUsageDescription` and `NSLocationAlwaysAndWhenInUseUsageDescription`.
* `CLLocationManager`: `allowsBackgroundLocationUpdates = true`, `pausesLocationUpdatesAutomatically = false`,
  `desiredAccuracy = kCLLocationAccuracyBest`, `activityType = .fitness`, `showsBackgroundLocationIndicator = true`.
* Buffer points locally (SQLite/Core Data) and upload in batches when online; use `BGTaskScheduler`/background `URLSession`
  for uploads.

## Contract (identical to the web client)
Base URL `https://your.domain/api/v1/`. All requests use JSON.

1. **Login**: `POST auth/token/` `{username, password}` → `{access, refresh}`. Send `Authorization: Bearer <access>`.
   Access tokens live 15 min; `POST auth/token/refresh/` `{refresh}` returns a new pair (refresh tokens rotate and old ones
   are blacklisted). `POST auth/logout/` `{refresh}` revokes. Store tokens in the Keychain.
2. **Start**: `POST activities/` `{"title":"Run","visibility":"private"|"group","group":<id|null>}` → `{id, ...}`.
   Only one active run per user (400 otherwise).
3. **Points**: `POST activities/{id}/points/`
   ```json
   {"points":[{"seq":0,"segment":0,"latitude":23.81,"longitude":90.41,"altitude":4.2,"speed":2.9,
               "accuracy":5.0,"recorded_at":"2026-12-13T05:30:01Z"}]}
   ```
   * `seq`: per-activity counter starting at 0, +1 for every stored point. **Idempotent**: re-sending the same `seq` is safe.
   * `segment`: start at 0, **+1 after every resume** so no distance is counted across a pause.
   * Max 500 points per request, rate limit 120 requests/min. Response `{"acked":[seqs...]}`: delete those locally.
   * `recorded_at` must be ISO-8601 UTC, not in the future and not older than 7 days.
4. **Pause / resume**: `POST activities/{id}/pause/` and `.../resume/` (best effort; points carry their own `segment`).
5. **Finish**: flush all points first, then `POST activities/{id}/finish/`. The **server recomputes** distance, duration,
   pace and speeds from the points (clients never submit totals) and returns the final activity. Points uploaded within 24 h
   after finishing (late offline sync) trigger a recomputation.
6. **Discard**: `POST activities/{id}/discard/`.

## Filtering rules the server applies (mirror them client-side for live stats)
Drop fixes with horizontal accuracy > 30 m; drop jumps implying > 12 m/s; ignore movements < 2 m; never add distance
between different `segment` values. See `apps/core/geo.py`.

## Privacy
Only the owner sees raw coordinates. Group members see a route only if the owner set `visibility=group`, the run is
finished, both are active members of that group, and the owner's start/end privacy zone is trimmed from the route.
