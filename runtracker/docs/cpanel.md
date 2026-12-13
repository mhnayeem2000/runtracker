# Deploying SpeedX on cPanel

The project includes a Passenger entry point and supports SQLite for local development plus MySQL/MariaDB or PostgreSQL in production. cPanel deployments require HTTPS for browser GPS and PWA installation.

## 1. Configure the domain and Python app

1. In cPanel, point `runner.webnestle.com` to this hosting account and enable AutoSSL/HTTPS for the domain.
2. Create a Python application for the domain using Python 3.11 or newer. Set the application URL to `/` and place the application root outside `public_html` if the host allows it.
3. Upload the project files to the application root. Do not upload `.env`, the local `db.sqlite3`, or a local virtual environment.
4. Set the startup file to `passenger_wsgi.py` and the entry point to `application`. cPanel may generate its own Passenger `.htaccess`; keep the generated file.

## 2. Set up the database and environment

1. In cPanel **MySQL Databases**, create a database and user, assign the user all privileges for that database, and note the exact names (cPanel commonly prefixes both).
2. Copy `.env.cpanel.example` to `.env` in the application root. Set `DJANGO_SECRET_KEY` to a new random value and replace the database name, user, and password with the exact cPanel values. Keep `SITE_URL`, `DJANGO_ALLOWED_HOSTS`, and `DJANGO_CSRF_TRUSTED_ORIGINS` set to the HTTPS domain shown in the example.
3. Do not reuse the development `.env` or its SQLite database in production. Keep `.env` private and outside the public document root.

Generate a secret locally with:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

If your hosting plan provides PostgreSQL instead, set `DB_ENGINE=postgresql` and use the PostgreSQL credentials and port from cPanel.

## 3. Install and initialize

In cPanel Terminal, run the activation command shown in **Setup Python App**, then change to the application root. The path below is a placeholder; use your account name, application root, and Python version from cPanel.

```bash
source /home/CPANEL_USER/virtualenv/APP_ROOT/3.11/bin/activate
cd /home/CPANEL_USER/APP_ROOT
export DJANGO_SETTINGS_MODULE=config.settings.prod
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_achievements
python manage.py collectstatic --noinput
python manage.py createsuperuser
python manage.py check --deploy
```

Replace the example paths with the actual paths and Python version. Do not run `makemigrations` on the server; generate and commit migrations during development. Make sure the application user can write to `media/` for uploaded profile pictures, `staticfiles/` during `collectstatic`, and `.cache/` for Django's file cache.

WhiteNoise serves collected static assets through Django. Uploaded media is separate: configure the domain's document root to expose the app's `media/` directory at `/media/` (a symlink from the document root is commonly used if the host permits it). Do not expose the application root or `.env`.

## 4. Restart and verify

Restart the Python application from **Setup Python App** after changing code or environment values. Then verify these URLs return successfully:

- `https://runner.webnestle.com/`
- `https://runner.webnestle.com/manifest.webmanifest` (`application/manifest+json`)
- `https://runner.webnestle.com/service-worker.js` (JavaScript, with root service-worker scope)
- `https://runner.webnestle.com/static/icons/pwa-icon-192.png`

Sign in and confirm uploaded profile images load from `/media/`. In a supported browser, use the app's **Install** button or browser **Install app / Add to Home Screen** action. On iPhone/iPad, use Safari's **Share → Add to Home Screen**. PWA installation requires valid HTTPS and a reachable manifest, icons, and service worker.

## Local development remains unchanged

`manage.py` still defaults to `config.settings.dev`. The local `.env.example` uses SQLite (`USE_SQLITE=1`); use the normal local instructions in the project README. Passenger configuration only applies to the cPanel deployment entry point.
