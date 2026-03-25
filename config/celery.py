# config/celery.py

import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('auction_platform')

# Load configuration from Django settings
app.config_from_object('django.conf:settings', namespace='CELERY')

# Auto-discover tasks from all registered Django apps
app.autodiscover_tasks()

# FIX #7: Removed duplicate beat_schedule - using settings.py as single source of truth
# The CELERY_BEAT_SCHEDULE in settings.py is now the only definition

# ==================== CELERY TASK CONFIGURATION ====================
app.conf.task_serializer = 'json'
app.conf.accept_content = ['json']
app.conf.result_serializer = 'json'
app.conf.timezone = 'UTC'
app.conf.enable_utc = True

# Task time limits
app.conf.task_track_started = True
app.conf.task_time_limit = 30 * 60  # 30 minutes hard limit
app.conf.task_soft_time_limit = 25 * 60  # 25 minutes soft limit

# Result backend settings
app.conf.result_expires = 3600  # Results expire after 1 hour
app.conf.result_backend_transport_options = {'master_name': 'mymaster'}

# ==================== CELERY WORKER CONFIGURATION ====================
app.conf.worker_prefetch_multiplier = 4
app.conf.worker_max_tasks_per_child = 1000
app.conf.worker_disable_rate_limits = False

# ==================== LOGGING ====================
app.conf.worker_hijack_root_logger = False

@app.task(bind=True)
def debug_task(self):
    """Debug task for testing Celery setup."""
    print(f'Request: {self.request!r}')
