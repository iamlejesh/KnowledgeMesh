
import os
from celery import Celery
from dotenv import load_dotenv

load_dotenv()

app = Celery(
    "knowledgemesh",
    broker=os.getenv("CELERY_BROKER_URL")
)

app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
)
