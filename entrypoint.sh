#!/bin/bash
set -e

echo "Running migrations..."
python manage.py migrate

echo "Starting Celery..."
celery -A quix_automation_api worker --autoscale=10,3 --concurrency=4 -l info -f celery.logs --detach &

echo "Starting Daphne..."
exec daphne -b 0.0.0.0 -p 8001 quix_automation_api.asgi:application
