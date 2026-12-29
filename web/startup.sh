#!/bin/sh
# Comanda de pornire pe App Service și în Docker.
set -e
python manage.py migrate --noinput
python manage.py ensure_admin
python manage.py collectstatic --noinput >/dev/null
exec gunicorn config.wsgi --bind "0.0.0.0:${PORT:-8000}" --workers 2 --threads 4 --timeout 60 --access-logfile -
