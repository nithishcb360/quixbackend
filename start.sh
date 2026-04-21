#!/bin/bash
python manage.py migrate
celery -A quix_automation_api worker --autoscale=10,3 --concurrency=4 -l info -f celery.logs --detach