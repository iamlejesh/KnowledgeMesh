
from infrastructure.opensearch.client import get_opensearch_client
from infrastructure.opensearch.mappings import DOCUMENT_INDEX


def build_filters(tenant_id, document_ids=None):
    filters = [
        {"term": {"tenant_id": tenant_id}}
    ]

    if document_ids is not None:
        filters.append({
            "terms": {
                "document_id": [str(doc_id) for doc_id in document_ids]
            }
        })

    return filters


def semantic_search(
    query_embedding,
    tenant_id,
    top_k=5,
    document_ids=None
):
    client = get_opensearch_client()

    response = client.search(
        index=DOCUMENT_INDEX,
        body={
            "size": top_k,
            "query": {
                "knn": {
                    "embedding": {
                        "vector": query_embedding,
                        "k": top_k,
                        "filter": {
                            "bool": {
                                "filter": build_filters(
                                    tenant_id, document_ids
                                )
                            }
                        }
                    }
                }
            }
        }
    )

    return response["hits"]["hits"]


def keyword_search(
    query_text,
    tenant_id,
    top_k=5,
    document_ids=None
):
    client = get_opensearch_client()

    response = client.search(
        index=DOCUMENT_INDEX,
        body={
            "size": top_k,
            "query": {
                "bool": {
                    "must": [
                        {"match": {"content": query_text}}
                    ],
                    "filter": build_filters(
                        tenant_id, document_ids
                    )
                }
            }
        }
    )

    return response["hits"]["hits"]


def hybrid_search(
    query_text,
    query_embedding,
    tenant_id,
    top_k=5,
    document_ids=None
):
    candidate_k = top_k * 3

    semantic_results = semantic_search(
        query_embedding,
        tenant_id,
        candidate_k,
        document_ids
    )

    keyword_results = keyword_search(
        query_text,
        tenant_id,
        candidate_k,
        document_ids
    )

    fused_results = {}
    rrf_constant = 60

    for results in (semantic_results, keyword_results):
        for rank, hit in enumerate(results, start=1):
            document_key = hit["_id"]

            if document_key not in fused_results:
                fused_results[document_key] = {
                    **hit,
                    "_rrf_score": 0.0,
                }

            fused_results[document_key]["_rrf_score"] += (
                1 / (rrf_constant + rank)
            )

    ranked_results = sorted(
        fused_results.values(),
        key=lambda hit: hit["_rrf_score"],
        reverse=True,
    )

    final_results = []
    document_counts = {}

    for hit in ranked_results:
        document_id = hit["_source"]["document_id"]

        if document_counts.get(document_id, 0) >= 2:
            continue

        final_results.append(hit)
        document_counts[document_id] = (
            document_counts.get(document_id, 0) + 1
        )

        if len(final_results) >= top_k:
            break

    return final_results

def get_document_chunks(tenant_id, document_ids):
    client = get_opensearch_client()

    response = client.search(
        index=DOCUMENT_INDEX,
        scroll="2m",
        body={
            "size": 1000,
            "query": {
                "bool": {
                    "filter": build_filters(tenant_id, document_ids)
                }
            },
            "sort": [
                {"document_id": "asc"},
                {"metadata.chunk_index": "asc"}
            ]
        }
    )

    all_chunks = response["hits"]["hits"]
    scroll_id = response.get("_scroll_id")

    try:
        while response["hits"]["hits"]:
            response = client.scroll(
                scroll_id=scroll_id,
                scroll="2m"
            )

            scroll_id = response.get("_scroll_id", scroll_id)
            all_chunks.extend(response["hits"]["hits"])

    finally:
        if scroll_id:
            client.clear_scroll(scroll_id=scroll_id)

    return all_chunks