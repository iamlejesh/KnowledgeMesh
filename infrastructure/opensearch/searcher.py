
from infrastructure.opensearch.client import get_opensearch_client
from infrastructure.opensearch.mappings import DOCUMENT_INDEX
from opensearchpy.helpers import scan

def semantic_search(query_embedding, tenant_id, top_k=5):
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
                            "term": {
                                "tenant_id": tenant_id
                            }
                        }
                    }
                }
            }
        }
    )

    return response["hits"]["hits"]

def keyword_search(query_text, tenant_id, top_k=5):
    client = get_opensearch_client()

    response = client.search(
        index=DOCUMENT_INDEX,
        body={
            "size": top_k,
            "query": {
                "bool": {
                    "must": [
                        {
                            "match": {
                                "content": query_text
                            }
                        }
                    ],
                    "filter": [
                        {
                            "term": {
                                "tenant_id": tenant_id
                            }
                        }
                    ]
                }
            }
        }
    )

    return response["hits"]["hits"]


def hybrid_search(query_text, query_embedding, tenant_id, top_k=5):
    client = get_opensearch_client()

    response = client.search(
        index=DOCUMENT_INDEX,
        body={
            "size": top_k,
            "query": {
                "bool": {
                    "filter": [
                        {
                            "term": {
                                "tenant_id": tenant_id
                            }
                        }
                    ],
                    "should": [
                        {
                            "knn": {
                                "embedding": {
                                    "vector": query_embedding,
                                    "k": top_k
                                }
                            }
                        },
                        {
                            "match": {
                                "content": {
                                    "query": query_text,
                                    "boost": 1.0
                                }
                            }
                        }
                    ],
                    "minimum_should_match": 1
                }
            }
        }
    )

    return response["hits"]["hits"]
