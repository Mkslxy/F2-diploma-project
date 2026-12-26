"""Celery application configuration with isolated queues and Beat reminders."""

from __future__ import annotations

import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("medcenter")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.task_default_queue = "default"
app.conf.task_routes = {
    "apps.analytics.tasks.recalc_workload": {"queue": "analytics"},
    "apps.analytics.tasks.reconcile_missed_workload": {"queue": "analytics"},
    "apps.analytics.tasks.send_booking_notification": {"queue": "notifications"},
    "apps.analytics.tasks.send_upcoming_reminders": {"queue": "notifications"},
}

app.conf.beat_schedule = {
    "send-upcoming-appointment-reminders": {
        "task": "apps.analytics.tasks.send_upcoming_reminders",
        "schedule": crontab(minute="*/15"),
    },
    "reconcile-missed-workload-metrics": {
        "task": "apps.analytics.tasks.reconcile_missed_workload",
        "schedule": crontab(minute="*/10"),
    },
}
