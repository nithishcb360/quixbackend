"""
Mark TestCaseExecution rows stuck in 'In Progress' beyond the configured window as Failed.

Run via cron every 10-15 minutes:
    python manage.py runscript cleanup_stuck_executions

Or via Celery beat by scheduling standard.tasks.cleanup_stuck_executions.

Optional env var: STUCK_EXECUTION_MAX_AGE_MINUTES (default 60)
"""
import os
from datetime import timedelta

from django.utils import timezone

from testapp.models import TestCaseExecution


def run():
    max_age_minutes = int(os.getenv("STUCK_EXECUTION_MAX_AGE_MINUTES", 60))
    cutoff = timezone.now() - timedelta(minutes=max_age_minutes)
    stuck = TestCaseExecution.objects.filter(status="In Progress", start_date__lt=cutoff)
    count = stuck.count()
    if count:
        stuck.update(
            status="Failed",
            end_date=timezone.now(),
            errors={"status": "failed", "error": f"Abandoned: exceeded {max_age_minutes} minute watchdog."},
        )
    print(f"Marked {count} stuck executions as Failed (older than {max_age_minutes} minutes).")
