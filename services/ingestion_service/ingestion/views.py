import json
from django.http import StreamingHttpResponse
from infrastructure.llm.rag_service import answer_question_stream
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from ingestion.services.tasks import ingest_document_task
from infrastructure.embeddings.embedder import embedder
from infrastructure.opensearch.searcher import semantic_search
from infrastructure.opensearch.searcher import hybrid_search
from infrastructure.llm.rag_service import answer_question
from infrastructure.llm.summarization_service import summarize_documents

@csrf_exempt
def start_ingestion(request):
    if request.method != "POST":
        return JsonResponse(
            {"error": "POST method required"},
            status=405,
        )
    api_key = request.headers.get("X-Internal-API-Key")

    if not api_key or api_key != settings.INTERNAL_API_KEY:
        return JsonResponse(
            {"error": "Unauthorized"},
            status=401,
        )

    try:
        data = json.loads(request.body)

        storage_path = data["storage_path"]
        tenant_id = data["tenant_id"]
        document_id = data["document_id"]

        task = ingest_document_task.delay(
            storage_path,
            tenant_id,
            document_id,
        )

        return JsonResponse({
            "message": "Ingestion queued successfully",
            "task_id": task.id,
            "document_id": document_id,
            "status": "queued",
        }, status=202)

    except (KeyError, ValueError, json.JSONDecodeError):
        return JsonResponse(
            {"error": "Invalid request data"},
            status=400,
        )


@csrf_exempt
def search_documents(request):
    if request.method != "POST":
        return JsonResponse(
            {"error": "POST method required"},
            status=405,
        )

    api_key = request.headers.get("X-Internal-API-Key")

    if not api_key or api_key != settings.INTERNAL_API_KEY:
        return JsonResponse(
            {"error": "Unauthorized"},
            status=401,
        )

    try:
        data = json.loads(request.body)

        query_text = data["query"]
        tenant_id = data["tenant_id"]
        top_k = int(data.get("top_k", 5))

        if not isinstance(query_text, str) or not query_text.strip():
            return JsonResponse(
                {"error": "Query cannot be empty"},
                status=400,
            )

        if top_k < 1 or top_k > 20:
            return JsonResponse(
                {"error": "top_k must be between 1 and 20"},
                status=400,
            )

        query_embedding = embedder.embed(query_text)[0].tolist()

        results = semantic_search(
            query_embedding=query_embedding,
            tenant_id=tenant_id,
            top_k=top_k,
        )

        return JsonResponse({
            "query": query_text,
            "tenant_id": tenant_id,
            "total_results": len(results),
            "results": [
                {
                    "document_id": hit["_source"]["document_id"],
                    "chunk_id": hit["_source"]["chunk_id"],
                    "content": hit["_source"]["content"],
                    "score": hit["_score"],
                }
                for hit in results
            ],
        })

    except (KeyError, ValueError, json.JSONDecodeError):
        return JsonResponse(
            {"error": "Invalid request data"},
            status=400,
        )



@csrf_exempt
def ask_documents(request):
    if request.method != "POST":
        return JsonResponse(
            {"error": "POST method required"},
            status=405,
        )

    api_key = request.headers.get("X-Internal-API-Key")

    if not api_key or api_key != settings.INTERNAL_API_KEY:
        return JsonResponse(
            {"error": "Unauthorized"},
            status=401,
        )

    try:
        data = json.loads(request.body)

        query = data["query"]
        tenant_id = data["tenant_id"]
        top_k = int(data.get("top_k", 5))
        document_ids = data.get("document_ids")
        conversation_memory = data.get("conversation_memory", "")

        if not isinstance(query, str) or not query.strip():
            return JsonResponse(
                {"error": "Query cannot be empty"},
                status=400,
            )

        if top_k < 1 or top_k > 20:
            return JsonResponse(
                {"error": "top_k must be between 1 and 20"},
                status=400,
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
                return JsonResponse(
                    {"error": "document_ids must be a non-empty list of positive integers"},
                    status=400,
                )

        result = answer_question(
            query=query,
            tenant_id=tenant_id,
            top_k=top_k,
            document_ids=document_ids,  conversation_memory=conversation_memory,
        )

        return JsonResponse({
            "query": query,
            "tenant_id": tenant_id,
            "answer": result["answer"],
            "sources": result["sources"],
        })

    except (KeyError, ValueError, json.JSONDecodeError):
        return JsonResponse(
            {"error": "Invalid request data"},
            status=400,
        )


@csrf_exempt
def stream_ask_documents(request):
    if request.method != "POST":
        return JsonResponse(
            {"error": "POST method required"},
            status=405,
        )

    api_key = request.headers.get("X-Internal-API-Key")

    if not api_key or api_key != settings.INTERNAL_API_KEY:
        return JsonResponse(
            {"error": "Unauthorized"},
            status=401,
        )

    try:
        data = json.loads(request.body)

        query = data["query"]
        tenant_id = data["tenant_id"]
        top_k = int(data.get("top_k", 5))
        document_ids = data.get("document_ids")
        conversation_memory = data.get("conversation_memory", "")

        if not isinstance(query, str) or not query.strip():
            return JsonResponse(
                {"error": "Query cannot be empty"},
                status=400,
            )

        if top_k < 1 or top_k > 20:
            return JsonResponse(
                {"error": "top_k must be between 1 and 20"},
                status=400,
            )

        if not isinstance(conversation_memory, str):
            return JsonResponse(
                {"error": "conversation_memory must be a string"},
                status=400,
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
                return JsonResponse(
                    {"error": "Invalid document_ids"},
                    status=400,
                )

    except (KeyError, ValueError, json.JSONDecodeError):
        return JsonResponse(
            {"error": "Invalid request data"},
            status=400,
        )

    def generate():
        try:
            for item in answer_question_stream(
                query=query.strip(),
                tenant_id=tenant_id,
                top_k=top_k,
                document_ids=document_ids,
                conversation_memory=conversation_memory,
            ):
                yield f"data: {json.dumps(item)}\n\n"

            yield f"data: {json.dumps({'done': True})}\n\n"

        except Exception as error:
            yield f"data: {json.dumps({'error': str(error)})}\n\n"

    return StreamingHttpResponse(
        generate(),
        content_type="text/event-stream",
    )


@csrf_exempt
def hybrid_search_documents(request):
    if request.method != "POST":
        return JsonResponse(
            {"error": "POST method required"},
            status=405,
        )

    api_key = request.headers.get("X-Internal-API-Key")

    if not api_key or api_key != settings.INTERNAL_API_KEY:
        return JsonResponse(
            {"error": "Unauthorized"},
            status=401,
        )

    try:
        data = json.loads(request.body)

        query_text = data["query"]
        tenant_id = data["tenant_id"]
        top_k = int(data.get("top_k", 5))

        if not isinstance(query_text, str) or not query_text.strip():
            return JsonResponse(
                {"error": "Query cannot be empty"},
                status=400,
            )

        if top_k < 1 or top_k > 20:
            return JsonResponse(
                {"error": "top_k must be between 1 and 20"},
                status=400,
            )

        query_embedding = embedder.embed(query_text)[0].tolist()

        results = hybrid_search(
            query_text=query_text,
            query_embedding=query_embedding,
            tenant_id=tenant_id,
            top_k=top_k,
        )

        return JsonResponse({
            "query": query_text,
            "tenant_id": tenant_id,
            "total_results": len(results),
            "search_type": "hybrid",
            "results": [
                {
                    "document_id": hit["_source"]["document_id"],
                    "chunk_id": hit["_source"]["chunk_id"],
                    "content": hit["_source"]["content"],
                    "score": hit["_score"],
                }
                for hit in results
            ],
        })

    except (KeyError, ValueError, json.JSONDecodeError):
        return JsonResponse(
            {"error": "Invalid request data"},
            status=400,
        )
    
@csrf_exempt
def summarize_documents_view(request):
    if request.method != "POST":
        return JsonResponse(
            {"error": "Only POST method is allowed."},
            status=405,
        )

    if request.headers.get("X-Internal-API-Key") != settings.INTERNAL_API_KEY:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    try:
        data = json.loads(request.body)

        tenant_id = data.get("tenant_id")
        document_ids = data.get("document_ids")

        if not tenant_id or not isinstance(document_ids, list) or not document_ids:
            return JsonResponse(
                {"error": "tenant_id and document_ids are required."},
                status=400,
            )

        result = summarize_documents(tenant_id, document_ids)

        return JsonResponse(result)

    except (ValueError, TypeError):
        return JsonResponse({"error": "Invalid request data."}, status=400)
    except Exception:
        return JsonResponse(
            {"error": "Document summarization failed."},
            status=500,
        )