# RunTracker: GPS Running Tracker (Django)

Django 5 · PostgreSQL · DRF + JWT · Bootstrap 5 · Chart.js · Leaflet + OpenStreetMap · vanilla-JS GPS engine with IndexedDB offline buffer.

> **Honest limitation:** the browser tracker works only while the page is open and active. iOS Safari suspends GPS when the
> screen locks or the app is backgrounded. Reliable background tracking needs a native Core Location app, which can use the
> same API (see `docs/ios-native-integration.md`).

## Quick start (development)

```bash
python3 -m venv venv && source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements/dev.txt
cp .env.example .env                                     # then edit (see below)

# PostgreSQL (recommended)
sudo -u postgres psql -c "CREATE USER runtracker WITH PASSWORD 'runtracker' CREATEDB;"
sudo -u postgres psql -c "CREATE DATABASE runtracker OWNER runtracker;"
#   ...or for a quick try without PostgreSQL set USE_SQLITE=1 in .env

python manage.py makemigrations      # generates migrations for all apps (first run only; commit them)
python manage.py migrate
python manage.py seed_achievements
python manage.py createsuperuser
python manage.py runserver
```
Open http://localhost:8000. Geolocation needs HTTPS or `localhost`; to test on a phone use an HTTPS tunnel or a staging domain.

### Install on mobile

SpeedX can be installed from a supported browser using **Install** or the browser’s **Add to Home Screen** option. Production installs require HTTPS; localhost is supported for development. The service worker caches the app shell and a generic offline page, but keeps personalized dashboard, account, and run data network-only.

GPS precision depends on the device, browser permission, and surroundings; software cannot turn an approximate network location into a GPS fix. Enable precise location for the site, allow the device time to get a fix, and try outdoors. Run points are recorded only when the reported accuracy is within the configured limit (20 m by default).

### Environment variables (`.env`)
See `.env.example`. Required: `DJANGO_SECRET_KEY` and database settings. Set `SHOP_WHATSAPP_NUMBER` to the store's international-format WhatsApp number if it differs from the default. Maps use Leaflet and OpenStreetMap tiles and need no API key.

### cPanel deployment
For `runner.webnestle.com`, Passenger, MySQL/MariaDB setup, static/media files, HTTPS, and PWA verification, follow [the cPanel deployment guide](docs/cpanel.md). Local development remains SQLite-based.

## Tests
```bash
USE_SQLITE=1 python manage.py test        # or against PostgreSQL: python manage.py test
```
Suites: GPS maths and filtering (`apps/core/tests`), **permissions/privacy** (`apps/running/tests/test_permissions.py`),
ingestion API and idempotency, groups and invitations, accounts, dashboard stats.

## Layout
```
config/            settings (base/dev/prod), urls, api_urls
apps/core          geo.py (haversine + track filtering), polyline, dates, rate limit, permissions, template filters
apps/accounts      registration, login, profile, password reset, JWT endpoints, image sanitising
apps/running       activities, services (start/pause/resume/finish), multi-category gear inventory with shoe mileage tracking, selectors (privacy gate), owner-only monthly history calendar and CSV export, API, GPX export
apps/gps_tracking  GPSPoint model, batch ingestion service + serializers
apps/groups        groups, memberships, hashed-token invitations, competitions, leaderboards
apps/dashboard     stats selectors, weekly distance goals, run streaks and dashboard, platform admin (suspend/activate)
apps/achievements  achievements + award rules (`seed_achievements`)
apps/notifications in-app notifications
apps/store         admin-managed gear products and WhatsApp ordering
templates/ static/ HTML components, Bootstrap theme, ES-module GPS engine (static/js/tracker), map modules
docs/ deploy/      architecture, iOS integration, deployment, gunicorn/nginx/systemd
```

## API (`/api/v1/`)
`auth/token/ · auth/token/refresh/ · auth/logout/ · me/ · activities/ (GET, POST) · activities/{id}/ (GET, PATCH, DELETE) ·
activities/{id}/{pause,resume,finish,discard}/ · activities/{id}/points/ · activities/{id}/route/ · routes/ ·
stats/{summary,weekly,monthly,records}/ · groups/ · groups/{id}/{members,leaderboard,invitations}/ ·
invitations/{token}/{accept,reject}/ · admin/stats/ · admin/users/{id}/{suspend,activate}/`
The web UI uses session auth + CSRF; native apps use JWT.

## What is not included yet
* **Migrations** are not pre-generated; run `makemigrations` once (this package was assembled without a database).
* PostGIS (schema is ready; see `docs/architecture.md`), Docker files, Redis cache, Celery.
* Starting a run requires a connection (the server issues the activity id); after that, tracking and finishing work offline.
* Public sharing is disabled (`ALLOW_PUBLIC_ACTIVITIES = False`).
* Frontend CDN assets (Bootstrap, Chart.js) are loaded without SRI hashes; pin them or self-host for production.
