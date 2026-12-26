#!/bin/sh
set -e

if [ "${RUN_MIGRATIONS:-true}" = "true" ] && [ "$1" = "gunicorn" ]; then
    python manage.py migrate --noinput
    python manage.py seed_demo
fi

exec "$@"
