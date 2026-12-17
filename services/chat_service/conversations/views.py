
import requests

from django.conf import settings
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework_simplejwt.authentication import JWTStatelessUserAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .models import Conversation, Message


# TENANT MEMBERSHIP VERIFICATION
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


# 1. CREATE CONVERSATION
@api_view(["POST"])
@authentication_classes([JWTStatelessUserAuthentication])
@permission_classes([IsAuthenticated])
def create_conversation(request):
    tenant_id = request.data.get("tenant_id")
    title = request.data.get("title", "New Conversation")

    if not tenant_id:
        return Response(
            {"error": "Tenant ID is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not isinstance(title, str) or not title.strip():
        return Response(
            {"error": "Title cannot be empty"},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not verify_tenant_membership(request, tenant_id):
        return Response(
            {"error": "You are not a member of this tenant"},
            status=status.HTTP_403_FORBIDDEN
        )

    conversation = Conversation.objects.create(
        tenant_id=tenant_id,
        user_id=request.user.id,
        title=title.strip()
    )

    return Response({
        "id": conversation.id,
        "tenant_id": conversation.tenant_id,
        "user_id": conversation.user_id,
        "title": conversation.title,
        "created_at": conversation.created_at
    }, status=status.HTTP_201_CREATED)


# 2. LIST CONVERSATIONS
@api_view(["GET"])
@authentication_classes([JWTStatelessUserAuthentication])
@permission_classes([IsAuthenticated])
def list_conversations(request):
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

    conversations = Conversation.objects.filter(
        tenant_id=tenant_id,
        user_id=request.user.id
    )

    data = [
        {
            "id": conversation.id,
            "title": conversation.title,
            "created_at": conversation.created_at,
            "updated_at": conversation.updated_at
        }
        for conversation in conversations
    ]

    return Response({
        "total_conversations": len(data),
        "conversations": data
    })


# 3. GET CONVERSATION WITH MESSAGES
@api_view(["GET"])
@authentication_classes([JWTStatelessUserAuthentication])
@permission_classes([IsAuthenticated])
def get_conversation(request, conversation_id):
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

    try:
        conversation = Conversation.objects.get(
            id=conversation_id,
            tenant_id=tenant_id,
            user_id=request.user.id
        )
    except Conversation.DoesNotExist:
        return Response(
            {"error": "Conversation not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    messages = [
        {
            "id": message.id,
            "role": message.role,
            "content": message.content,
            "sources": message.sources,
            "created_at": message.created_at
        }
        for message in conversation.messages.all()
    ]

    return Response({
        "id": conversation.id,
        "tenant_id": conversation.tenant_id,
        "title": conversation.title,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "messages": messages
    })


# 4. ADD MESSAGE
@api_view(["POST"])
@authentication_classes([JWTStatelessUserAuthentication])
@permission_classes([IsAuthenticated])
def add_message(request, conversation_id):
    tenant_id = request.data.get("tenant_id")
    role = request.data.get("role")
    content = request.data.get("content")
    sources = request.data.get("sources", [])

    if not tenant_id or not role or not content:
        return Response(
            {"error": "Tenant ID, role and content are required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    if role != "user":
        return Response(
            {"error": "Only user messages can be added through this endpoint"},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not isinstance(content, str) or not content.strip():
        return Response(
            {"error": "Message content cannot be empty"},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not isinstance(sources, list):
        return Response(
            {"error": "Sources must be a list"},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not verify_tenant_membership(request, tenant_id):
        return Response(
            {"error": "You are not a member of this tenant"},
            status=status.HTTP_403_FORBIDDEN
        )

    try:
        conversation = Conversation.objects.get(
            id=conversation_id,
            tenant_id=tenant_id,
            user_id=request.user.id
        )
    except Conversation.DoesNotExist:
        return Response(
            {"error": "Conversation not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    message = Message.objects.create(
        conversation=conversation,
        role="user",
        content=content.strip()
    )

    conversation.save()

    return Response({
        "id": message.id,
        "conversation_id": conversation.id,
        "role": message.role,
        "content": message.content,
        "created_at": message.created_at
    }, status=status.HTTP_201_CREATED)


# 5. SEND MESSAGE TO AI (RAG INTEGRATION)
@api_view(["POST"])
@authentication_classes([JWTStatelessUserAuthentication])
@permission_classes([IsAuthenticated])
def send_message(request, conversation_id):
    tenant_id = request.data.get("tenant_id")
    query = request.data.get("query")
    top_k = request.data.get("top_k", 5)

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

    try:
        top_k = int(top_k)
        if top_k < 1:
            raise ValueError
    except (TypeError, ValueError):
        return Response(
            {"error": "top_k must be a positive integer"},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not verify_tenant_membership(request, tenant_id):
        return Response(
            {"error": "You are not a member of this tenant"},
            status=status.HTTP_403_FORBIDDEN
        )

    try:
        conversation = Conversation.objects.get(
            id=conversation_id,
            tenant_id=tenant_id,
            user_id=request.user.id
        )
    except Conversation.DoesNotExist:
        return Response(
            {"error": "Conversation not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    user_message = Message.objects.create(
        conversation=conversation,
        role="user",
        content=query.strip()
    )

    try:
        rag_response = requests.post(
            f"{settings.DOCUMENT_SERVICE_URL}/api/documents/ask/",
            json={
                "tenant_id": tenant_id,
                "query": query.strip(),
                "top_k": top_k
            },
            headers={
                "Authorization": request.headers.get("Authorization")
            },
            timeout=60
        )

        rag_response.raise_for_status()
        result = rag_response.json()

        answer = result.get("answer")
        sources = result.get("sources", [])

        if not isinstance(answer, str) or not answer:
            raise ValueError("Invalid answer received")

        if not isinstance(sources, list):
            sources = []

    except (requests.RequestException, ValueError):
        return Response(
            {"error": "Unable to generate AI answer"},
            status=status.HTTP_502_BAD_GATEWAY
        )

    assistant_message = Message.objects.create(
        conversation=conversation,
        role="assistant",
        content=answer,
        sources=sources
    )

    conversation.save()

    return Response({
        "conversation_id": conversation.id,
        "user_message": {
            "id": user_message.id,
            "content": user_message.content
        },
        "assistant_message": {
            "id": assistant_message.id,
            "content": assistant_message.content,
            "sources": assistant_message.sources
        }
    }, status=status.HTTP_200_OK)
