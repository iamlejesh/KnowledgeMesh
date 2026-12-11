
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser
import requests
from django.conf import settings
from .models import Document


def verify_tenant_membership(request, tenant_id):
    try:
        response = requests.post(
            f"{settings.AUTH_SERVICE_URL}/api/auth/tenants/verify/",
            json={'tenant_id': tenant_id},
            headers={
                'Authorization': f'Bearer {request.auth}',
                'X-Internal-API-Key': settings.INTERNAL_API_KEY
            },
            timeout=5
        )

        if response.status_code == 200:
            return response.json().get('is_member', False)

        return False

    except requests.RequestException:
        return False


class DocumentUploadView(APIView):

    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):

        tenant_id = request.data.get('tenant_id')
        title = request.data.get('title')
        uploaded_file = request.FILES.get('file')

        if not tenant_id or not title or not uploaded_file:
            return Response(
                {"error": "Tenant ID, title and file are required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not verify_tenant_membership(request, tenant_id):
            return Response(
                {'error': 'You are not a member of this tenant'},
                status=status.HTTP_403_FORBIDDEN
            )

        document = Document.objects.create(
            tenant_id=tenant_id,
            uploaded_by_id=request.user.id,
            title=title,
            file=uploaded_file
        )

        return Response(
            {
                "message": "Document uploaded successfully",
                "document_id": document.id,
                "title": document.title,
                "tenant_id": document.tenant_id,
                "status": document.status
            },
            status=status.HTTP_201_CREATED
        )


class DocumentListView(APIView):

    def get(self, request):

        tenant_id = request.query_params.get('tenant_id')

        if not tenant_id:
            return Response(
                {"error": "Tenant ID is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not verify_tenant_membership(request, tenant_id):
            return Response(
                {'error': 'You are not a member of this tenant'},
                status=status.HTTP_403_FORBIDDEN
            )

        documents = Document.objects.filter(
            tenant_id=tenant_id
        )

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

        return Response({
            "documents": result
        })


class DocumentDeleteView(APIView):

    def delete(self, request, document_id):

        tenant_id = request.data.get('tenant_id')

        if not tenant_id:
            return Response(
                {"error": "Tenant ID is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not verify_tenant_membership(request, tenant_id):
            return Response(
                {'error': 'You are not a member of this tenant'},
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
