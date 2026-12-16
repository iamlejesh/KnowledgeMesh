
import os
import sys
from pathlib import Path

from celery import Celery
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
INGESTION_DIR = ROOT_DIR / "services" / "ingestion_service"

sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(INGESTION_DIR))

load_dotenv(ROOT_DIR / ".env")

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "ingestion_config.settings"
)

app = Celery(
    "knowledgemesh",
    broker=os.getenv("CELERY_BROKER_URL")
)

app.config_from_object(
    "django.conf:settings",
    namespace="CELERY"
)

app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
)

app.conf.imports = (
    "ingestion.services.tasks",
)
