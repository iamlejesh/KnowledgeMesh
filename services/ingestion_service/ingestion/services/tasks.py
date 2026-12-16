import requests
import logging

from celery import shared_task
from django.conf import settings
from ingestion.services.pipeline import process_document

logger = logging.getLogger(__name__)


def update_document_status(document_id, tenant_id, new_status):
    response = requests.post(
        f"{settings.DOCUMENT_SERVICE_URL}/api/documents/status/update/",
        json={
            "document_id": document_id,
            "tenant_id": tenant_id,
            "status": new_status
        },
        headers={
            "X-Internal-API-Key": settings.INTERNAL_API_KEY
        },
        timeout=10
    )

    response.raise_for_status()


@shared_task(bind=True, max_retries=3)
def ingest_document_task(self, storage_path, tenant_id, document_id):
    try:
        result = process_document(
            storage_path=storage_path,
            tenant_id=tenant_id,
            document_id=document_id,
        )

        try:
            update_document_status(document_id, tenant_id, "completed")
        except requests.RequestException:
            logger.exception("Failed to update document status to completed")

        return result

    except Exception as exc:
        if self.request.retries >= self.max_retries:
            try:
                update_document_status(document_id, tenant_id, "failed")
            except requests.RequestException:
                logger.exception("Failed to update document status to failed")

            raise

        raise self.retry(exc=exc, countdown=10)