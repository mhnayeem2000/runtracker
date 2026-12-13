# Deployment (Ubuntu + PostgreSQL + Gunicorn + Nginx)

1. **Server packages**: `sudo apt install python3-venv postgresql nginx certbot python3-certbot-nginx`
2. **Database**
   ```sql
   CREATE USER runtracker WITH PASSWORD 'strong-password';
   CREATE DATABASE runtracker OWNER runtracker;
   ```
3. **Code**: place the project in `/srv/runtracker`, then
   ```bash
   python3 -m venv venv && venv/bin/pip install -r requirements/prod.txt
   cp .env.example .env   # edit: DJANGO_SECRET_KEY, DB_*, DJANGO_ALLOWED_HOSTS, DJANGO_CSRF_TRUSTED_ORIGINS=https://your.domain,
                          #       EMAIL_*, SITE_URL=https://your.domain, DJANGO_DEBUG=0
   export DJANGO_SETTINGS_MODULE=config.settings.prod
   venv/bin/python manage.py makemigrations   # only if the repo has no migrations yet; commit the result
   venv/bin/python manage.py migrate
   venv/bin/python manage.py seed_achievements
   venv/bin/python manage.py collectstatic --noinput
   venv/bin/python manage.py createsuperuser
   venv/bin/python manage.py check --deploy
   ```
4. **Gunicorn**: copy `deploy/runtracker.service` to `/etc/systemd/system/`, then
   `sudo systemctl daemon-reload && sudo systemctl enable --now runtracker`.
5. **Nginx + TLS**: copy `deploy/nginx.conf` to `/etc/nginx/sites-available/runtracker`, symlink into `sites-enabled`, run `sudo certbot --nginx -d your.domain`, `sudo nginx -t && sudo systemctl reload nginx`.
6. **Maps**: the app uses Leaflet with the official OpenStreetMap tile endpoint; no map API key is required. Production sends the site origin as the tile request referrer, as required by the [tile usage policy](https://operations.osmfoundation.org/policies/tiles/). Keep visible OpenStreetMap attribution and follow the policy.
7. **Backups**: nightly `pg_dump`, and back up `/srv/runtracker/media`.
8. **Scaling notes**: move the cache to Redis (rate limiting across workers/servers), run several Gunicorn instances behind Nginx, add a PgBouncer pool, and partition `gps_tracking_gpspoint` by month when it reaches hundreds of millions of rows.

## Geolocation requires HTTPS
Browsers only expose `navigator.geolocation` on secure origins (HTTPS or `localhost`). To test on a phone during development use an HTTPS tunnel (e.g. a dev tunnelling service) or deploy to a staging domain.
