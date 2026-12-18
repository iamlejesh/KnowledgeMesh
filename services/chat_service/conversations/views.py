
import requests
from django.http import StreamingHttpResponse
from django.conf import settings
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from django.shortcuts import get_object_or_404
import json
from rest_framework_simplejwt.authentication import JWTStatelessUserAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from infrastructure.llm.groq_client import (
    generate_answer,
    generate_answer_stream,
)
from .models import Conversation, Message
from .memory_service import update_conversation_memory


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


# 5. SEND MESSAGE TO AI (NORMAL CHAT + RAG)
@api_view(["POST"])
@authentication_classes([JWTStatelessUserAuthentication])
@permission_classes([IsAuthenticated])
def send_message(request, conversation_id):
    tenant_id = request.data.get("tenant_id")
    query = request.data.get("query")
    mode = request.data.get("mode", "document")
    top_k = request.data.get("top_k", 5)
    document_ids = request.data.get("document_ids")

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

    if mode not in ["normal", "document"]:
        return Response(
            {"error": "mode must be either normal or document"},
            status=status.HTTP_400_BAD_REQUEST
        )

    if mode == "document":
        try:
            top_k = int(top_k)

            if top_k < 1 or top_k > 20:
                raise ValueError

        except (TypeError, ValueError):
            return Response(
                {"error": "top_k must be between 1 and 20"},
                status=status.HTTP_400_BAD_REQUEST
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
                        "error": (
                            "document_ids must be a non-empty "
                            "list of positive integers"
                        )
                    },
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

    # NORMAL CHAT MODE
    if mode == "normal":

        previous_messages = conversation.messages.order_by(
            "created_at"
        )[:10]

        conversation_history = []

        for message in previous_messages:
            conversation_history.append(
                f"{message.role}: {message.content}"
            )

        conversation_history.append(f"user: {query.strip()}")

        system_prompt = f"""
You are a helpful general-purpose AI assistant.

Previous conversation memory:
{conversation.memory_summary or "No previous memory available."}

Answer the user's latest question directly and accurately.
Use previous conversation context when relevant.
Do not invent information.
Do not add unrelated introductions.
"""

        user_prompt = "\n\n".join(conversation_history)

        user_message = Message.objects.create(
            conversation=conversation,
            role="user",
            content=query.strip()
        )

        try:
            answer = generate_answer(
                system_prompt,
                user_prompt
            )

            if not isinstance(answer, str) or not answer.strip():
                raise ValueError("Invalid answer received from Groq")

            sources = []

        except Exception as exc:
            return Response(
                {
                    "error": "Normal Chat generation failed",
                    "details": str(exc)
                },
                status=status.HTTP_502_BAD_GATEWAY
            )

    # DOCUMENT CHAT MODE (RAG)
    else:

        user_message = Message.objects.create(
            conversation=conversation,
            role="user",
            content=query.strip()
        )

        payload = {
            "tenant_id": tenant_id,
            "query": query.strip(),
            "top_k": top_k,
            "conversation_memory": conversation.memory_summary
        }

        if document_ids is not None:
            payload["document_ids"] = document_ids

        try:
            rag_response = requests.post(
                f"{settings.DOCUMENT_SERVICE_URL}/api/documents/ask/",
                json=payload,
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

        except requests.RequestException as exc:
            return Response(
                {
                    "error": "Document Service request failed",
                    "details": str(exc),
                    "downstream_status": (
                        exc.response.status_code
                        if exc.response is not None else None
                    ),
                    "downstream_response": (
                        exc.response.text
                        if exc.response is not None else None
                    ),
                },
                status=status.HTTP_502_BAD_GATEWAY
            )

        except ValueError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_502_BAD_GATEWAY
            )

    # SAVE ASSISTANT MESSAGE
    assistant_message = Message.objects.create(
        conversation=conversation,
        role="assistant",
        content=answer,
        sources=sources
    )

    # UPDATE CONVERSATION MEMORY
    try:
        recent_messages = conversation.messages.order_by(
            "-created_at"
        )[:20]

        conversation_history = "\n".join(
            f"{message.role}: {message.content}"
            for message in reversed(recent_messages)
        )

        updated_memory = update_conversation_memory(
            conversation.memory_summary,
            conversation_history
        )

        conversation.memory_summary = updated_memory

        conversation.save(
            update_fields=["memory_summary", "updated_at"]
        )

    except Exception as exc:
        print(f"Conversation memory update failed: {exc}")

    return Response({
        "conversation_id": conversation.id,
        "mode": mode,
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

@api_view(["POST"])
@authentication_classes([JWTStatelessUserAuthentication])
@permission_classes([IsAuthenticated])
def stream_message(request, conversation_id):
    tenant_id = request.data.get("tenant_id")
    query = request.data.get("query", "").strip()
    mode = request.data.get("mode", "normal")
    top_k = request.data.get("top_k", 5)
    document_ids = request.data.get("document_ids")

    if not tenant_id or not query:
        return Response(
            {"error": "Tenant ID and query are required"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if mode not in ["normal", "document"]:
        return Response(
            {"error": "Invalid chat mode"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if mode == "document":
        try:
            top_k = int(top_k)
            if top_k < 1 or top_k > 20:
                raise ValueError
        except (TypeError, ValueError):
            return Response(
                {"error": "top_k must be between 1 and 20"},
                status=status.HTTP_400_BAD_REQUEST,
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

    if not verify_tenant_membership(request, tenant_id):
        return Response(
            {"error": "You are not a member of this tenant"},
            status=status.HTTP_403_FORBIDDEN,
        )

    conversation = get_object_or_404(
        Conversation,
        id=conversation_id,
        tenant_id=tenant_id,
        user_id=request.user.id,
    )

    user_message = Message.objects.create(
        conversation=conversation,
        role="user",
        content=query,
    )

    def generate():
        full_response = ""
        sources = []

        try:
            if mode == "normal":
                previous_messages = conversation.messages.exclude(
                    id=user_message.id
                ).order_by("-created_at")[:10]

                conversation_history = [
                    f"{message.role}: {message.content}"
                    for message in reversed(previous_messages)
                ]

                conversation_history.append(f"user: {query}")

                system_prompt = f"""
You are a helpful general-purpose AI assistant.

Previous conversation memory:
{conversation.memory_summary or "No previous memory available."}

Answer the user's latest question directly and accurately.
Use previous conversation context when relevant.
Do not invent information.
Do not add unrelated introductions.
"""

                user_prompt = "\n\n".join(conversation_history)

                for chunk in generate_answer_stream(
                    system_prompt,
                    user_prompt,
                ):
                    full_response += chunk
                    yield f"data: {json.dumps({'chunk': chunk})}\n\n"

            else:
                payload = {
                    "tenant_id": tenant_id,
                    "query": query,
                    "top_k": top_k,
                    "conversation_memory": conversation.memory_summary or "",
                }

                if document_ids is not None:
                    payload["document_ids"] = document_ids

                with requests.post(
                    f"{settings.DOCUMENT_SERVICE_URL}/api/documents/stream-ask/",
                    json=payload,
                    headers={
                        "Authorization": request.headers.get("Authorization"),
                    },
                    stream=True,
                    timeout=(5, 300),
                ) as response:

                    response.raise_for_status()

                    for line in response.iter_lines():
                        if not line:
                            continue

                        if isinstance(line, bytes):
                            line = line.decode("utf-8")

                        if not line.startswith("data:"):
                            continue

                        event = json.loads(line[5:].strip())

                        if event.get("type") == "sources":
                            sources = event.get("sources", [])

                            yield f"data: {json.dumps({'sources': sources})}\n\n"

                        elif event.get("type") == "chunk":
                            chunk = event.get("content", "")
                            full_response += chunk

                            yield f"data: {json.dumps({'chunk': chunk})}\n\n"

                        elif event.get("error"):
                            raise RuntimeError(event["error"])

            assistant_message = Message.objects.create(
                conversation=conversation,
                role="assistant",
                content=full_response,
                sources=sources,
            )

            try:
                recent_messages = conversation.messages.order_by(
                    "-created_at"
                )[:20]

                conversation_history = "\n".join(
                    f"{message.role}: {message.content}"
                    for message in reversed(recent_messages)
                )

                updated_memory = update_conversation_memory(
                    conversation.memory_summary,
                    conversation_history,
                )

                conversation.memory_summary = updated_memory

                conversation.save(
                    update_fields=["memory_summary", "updated_at"]
                )

            except Exception as memory_error:
                print(f"Conversation memory update failed: {memory_error}")

            yield f"data: {json.dumps({'done': True})}\n\n"

        except Exception as error:
            yield f"data: {json.dumps({'error': str(error)})}\n\n"

    return StreamingHttpResponse(
        generate(),
        content_type="text/event-stream",
    )
