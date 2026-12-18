
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser
import requests
import json
from django.conf import settings
from .models import Document
from infrastructure.storage.supabase_storage import upload_file
from django.http import StreamingHttpResponse

def verify_tenant_membership(request, tenant_id):
    try:
        response = requests.post(
            f"{settings.AUTH_SERVICE_URL}/api/auth/tenants/verify/",
            json={"tenant_id": tenant_id},
            headers={
                "Authorization": f"Bearer {request.auth}",
                "X-Internal-API-Key": settings.INTERNAL_API_KEY
            },
            timeout=5
        )

        if response.status_code == 200:
            return response.json().get("is_member", False)

        return False

    except requests.RequestException:
        return False


from pathlib import Path
class DocumentUploadView(APIView):

    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        tenant_id = request.data.get("tenant_id")
        title = request.data.get("title")
        uploaded_file = request.FILES.get("file")

        if not tenant_id or not title or not uploaded_file:
            return Response(
                {"error": "Tenant ID, title and file are required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        allowed_extensions = {
            ".pdf", ".docx", ".pptx", ".xlsx",
            ".html", ".htm", ".txt",
        }

        file_extension = Path(uploaded_file.name).suffix.lower()

        if file_extension not in allowed_extensions:
            return Response(
                {
                    "error": "Unsupported file format.",
                    "supported_formats": sorted(allowed_extensions),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not verify_tenant_membership(request, tenant_id):
            return Response(
                {"error": "You are not a member of this tenant"},
                status=status.HTTP_403_FORBIDDEN
            )

        document = Document.objects.create(
            tenant_id=tenant_id,
            uploaded_by_id=request.user.id,
            title=title,
            file=uploaded_file
        )

        storage_path = (
            f"tenant_{tenant_id}/{document.id}/"
            f"{document.file.name.split('/')[-1]}"
        )

        try:
            document.file.open("rb")
            upload_file(document.file, storage_path)
            document.file.close()

            response = requests.post(
                f"{settings.INGESTION_SERVICE_URL}/api/ingestion/start/",
                json={
                    "storage_path": storage_path,
                    "tenant_id": tenant_id,
                    "document_id": document.id
                },
                headers={
                    "X-Internal-API-Key": settings.INTERNAL_API_KEY
                },
                timeout=10
            )

            response.raise_for_status()

            document.status = "processing"
            document.save(update_fields=["status"])

        except Exception as exc:
            document.status = "failed"
            document.save(update_fields=["status"])

            return Response(
                {
                    "error": "Document uploaded but ingestion could not be started",
                    "details": str(exc)
                },
                status=status.HTTP_502_BAD_GATEWAY
            )

        return Response(
            {
                "message": "Document uploaded and ingestion queued",
                "document_id": document.id,
                "title": document.title,
                "tenant_id": document.tenant_id,
                "status": "processing"
            },
            status=status.HTTP_201_CREATED
        )


class DocumentListView(APIView):

    def get(self, request):
        tenant_id = request.query_params.get("tenant_id")

        if not tenant_id:
            return Response(
                {"error": "Tenant ID is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not verify_tenant_membership(request, tenant_id):
            return Response(
                {"error": "You are not a member of this tenant"},
                status=status.HTTP_403_FORBIDDEN
            )

        documents = Document.objects.filter(tenant_id=tenant_id)

        result = []

        for document in documents:
            result.append({
                "document_id": document.id,
                "title": document.title,
                "tenant_id": document.tenant_id,
                "uploaded_by_id": document.uploaded_by_id,
                "file": document.file.url,
                "status": document.status,
                "created_at": document.created_at
            })

        return Response({"documents": result})


class DocumentDeleteView(APIView):

    def delete(self, request, document_id):
        tenant_id = request.data.get("tenant_id")

        if not tenant_id:
            return Response(
                {"error": "Tenant ID is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not verify_tenant_membership(request, tenant_id):
            return Response(
                {"error": "You are not a member of this tenant"},
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            document = Document.objects.get(
                id=document_id,
                tenant_id=tenant_id
            )
        except Document.DoesNotExist:
            return Response(
                {"error": "Document not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        document.file.delete(save=False)
        document.delete()

        return Response(
            {"message": "Document deleted successfully"},
            status=status.HTTP_200_OK
        )


class DocumentStatusUpdateView(APIView):

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        api_key = request.headers.get("X-Internal-API-Key")

        if api_key != settings.INTERNAL_API_KEY:
            return Response(
                {"error": "Unauthorized"},
                status=status.HTTP_401_UNAUTHORIZED
            )

        document_id = request.data.get("document_id")
        tenant_id = request.data.get("tenant_id")
        new_status = request.data.get("status")

        if new_status not in ["completed", "failed"]:
            return Response(
                {"error": "Invalid status"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            document = Document.objects.get(
                id=document_id,
                tenant_id=tenant_id
            )
        except Document.DoesNotExist:
            return Response(
                {"error": "Document not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        document.status = new_status
        document.save(update_fields=["status"])

        return Response({"message": "Document status updated"})


class DocumentAskView(APIView):

    def post(self, request):
        tenant_id = request.data.get("tenant_id")
        query = request.data.get("query")
        top_k = request.data.get("top_k", 5)
        document_ids = request.data.get("document_ids")
        conversation_memory = request.data.get(
            "conversation_memory", ""
        )

        if not tenant_id or not query:
            return Response(
                {"error": "Tenant ID and query are required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not isinstance(query, str) or not query.strip():
            return Response(
                {"error": "Query cannot be empty"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not isinstance(conversation_memory, str):
            return Response(
                {"error": "conversation_memory must be a string"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            top_k = int(top_k)
            if top_k < 1 or top_k > 20:
                raise ValueError
        except (ValueError, TypeError):
            return Response(
                {"error": "top_k must be between 1 and 20"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not verify_tenant_membership(request, tenant_id):
            return Response(
                {"error": "You are not a member of this tenant"},
                status=status.HTTP_403_FORBIDDEN
            )

        if document_ids is not None:
            if (
                not isinstance(document_ids, list)
                or not document_ids
                or any(
                    isinstance(doc_id, bool)
                    or not isinstance(doc_id, int)
                    or doc_id <= 0
                    for doc_id in document_ids
                )
            ):
                return Response(
                    {
                        "error": "document_ids must be a non-empty list of positive integers"
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            selected_documents = Document.objects.filter(
                id__in=document_ids,
                tenant_id=tenant_id,
                status="completed"
            )

            if selected_documents.count() != len(set(document_ids)):
                return Response(
                    {
                        "error": "One or more selected documents are unavailable or not completed"
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

        try:
            payload = {
                "query": query,
                "tenant_id": tenant_id,
                "top_k": top_k,
                "conversation_memory": conversation_memory
            }

            if document_ids is not None:
                payload["document_ids"] = document_ids

            response = requests.post(
                f"{settings.INGESTION_SERVICE_URL}/api/ingestion/ask/",
                json=payload,
                headers={
                    "X-Internal-API-Key": settings.INTERNAL_API_KEY
                },
                timeout=60
            )

            response.raise_for_status()

            result = response.json()

            source_document_ids = [
                source["document_id"]
                for source in result.get("sources", [])
            ]

            documents = Document.objects.filter(
                id__in=source_document_ids,
                tenant_id=tenant_id
            ).values("id", "title")

            title_map = {
                str(document["id"]): document["title"]
                for document in documents
            }

            for source in result.get("sources", []):
                source["document_title"] = title_map.get(
                    str(source["document_id"]),
                    "Unknown document"
                )

            return Response(result, status=status.HTTP_200_OK)

        except requests.RequestException as exc:
            return Response(
                {
                    "error": "Unable to generate answer",
                    "details": str(exc)
                },
                status=status.HTTP_502_BAD_GATEWAY
            )



class DocumentStreamAskView(APIView):

    def post(self, request):
        tenant_id = request.data.get("tenant_id")
        query = request.data.get("query")
        top_k = request.data.get("top_k", 5)
        document_ids = request.data.get("document_ids")
        conversation_memory = request.data.get(
            "conversation_memory", ""
        )

        if not tenant_id or not query:
            return Response(
                {"error": "Tenant ID and query are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(query, str) or not query.strip():
            return Response(
                {"error": "Query cannot be empty"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(conversation_memory, str):
            return Response(
                {"error": "conversation_memory must be a string"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            top_k = int(top_k)

            if top_k < 1 or top_k > 20:
                raise ValueError

        except (ValueError, TypeError):
            return Response(
                {"error": "top_k must be between 1 and 20"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not verify_tenant_membership(request, tenant_id):
            return Response(
                {"error": "You are not a member of this tenant"},
                status=status.HTTP_403_FORBIDDEN,
            )

        if document_ids is not None:
            if (
                not isinstance(document_ids, list)
                or not document_ids
                or any(
                    isinstance(doc_id, bool)
                    or not isinstance(doc_id, int)
                    or doc_id <= 0
                    for doc_id in document_ids
                )
            ):
                return Response(
                    {"error": "Invalid document_ids"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            selected_documents = Document.objects.filter(
                id__in=document_ids,
                tenant_id=tenant_id,
                status="completed",
            )

            if selected_documents.count() != len(set(document_ids)):
                return Response(
                    {
                        "error": (
                            "One or more selected documents are "
                            "unavailable or not completed"
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        payload = {
            "query": query.strip(),
            "tenant_id": tenant_id,
            "top_k": top_k,
            "conversation_memory": conversation_memory,
        }

        if document_ids is not None:
            payload["document_ids"] = document_ids

        try:
            upstream_response = requests.post(
                f"{settings.INGESTION_SERVICE_URL}/api/ingestion/stream-ask/",
                json=payload,
                headers={
                    "X-Internal-API-Key": settings.INTERNAL_API_KEY,
                },
                stream=True,
                timeout=(5, 300),
            )

            upstream_response.raise_for_status()

        except requests.RequestException as exc:
            return Response(
                {
                    "error": "Ingestion Service streaming request failed",
                    "details": str(exc),
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )

        def generate():
            try:
                for line in upstream_response.iter_lines(
                    decode_unicode=True
                ):
                    if not line:
                        continue

                    if isinstance(line, bytes):
                        line = line.decode("utf-8")

                    if not line.startswith("data:"):
                        continue

                    raw_data = line[5:].strip()

                    try:
                        event = json.loads(raw_data)

                        if event.get("type") == "sources":
                            source_document_ids = [
                                source["document_id"]
                                for source in event.get("sources", [])
                            ]

                            documents = Document.objects.filter(
                                id__in=source_document_ids,
                                tenant_id=tenant_id,
                            ).values("id", "title")

                            title_map = {
                                str(document["id"]): document["title"]
                                for document in documents
                            }

                            for source in event.get("sources", []):
                                source["document_title"] = title_map.get(
                                    str(source["document_id"]),
                                    "Unknown document",
                                )

                            raw_data = json.dumps(event)

                    except (json.JSONDecodeError, KeyError, TypeError):
                        pass

                    yield f"data: {raw_data}\n\n"

            finally:
                upstream_response.close()

        return StreamingHttpResponse(
            generate(),
            content_type="text/event-stream",
        )


class DocumentSummarizeView(APIView):
    def post(self, request):
        tenant_id = request.data.get("tenant_id")
        document_ids = request.data.get("document_ids")

        if not tenant_id or not isinstance(document_ids, list) or not document_ids:
            return Response(
                {"error": "tenant_id and document_ids are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not verify_tenant_membership(request, tenant_id):
            return Response(
                {"error": "You are not a member of this tenant."},
                status=status.HTTP_403_FORBIDDEN,
            )

        documents = Document.objects.filter(
            id__in=document_ids,
            tenant_id=tenant_id,
            status="completed",
        )

        if documents.count() != len(set(document_ids)):
            return Response(
                {"error": "Some selected documents are unavailable or not completed."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            response = requests.post(
                f"{settings.INGESTION_SERVICE_URL}/api/ingestion/summarize/",
                json={
                    "tenant_id": tenant_id,
                    "document_ids": document_ids,
                },
                headers={
                    "X-Internal-API-Key": settings.INTERNAL_API_KEY,
                },
                timeout=120,
            )

            return Response(
                response.json(),
                status=response.status_code,
            )

        except requests.RequestException:
            return Response(
                {"error": "Ingestion Service is unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
