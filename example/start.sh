#!/bin/sh
# Start the hosted demo: a fresh database with new demo data on each start.
set -e
python manage.py migrate --noinput
python manage.py seed_demo
exec gunicorn demo.wsgi --bind "0.0.0.0:${PORT:-8000}" --workers "${WEB_CONCURRENCY:-2}" --access-logfile -
