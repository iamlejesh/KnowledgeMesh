
from datetime import datetime, timezone
from uuid import uuid4

from infrastructure.opensearch.client import get_opensearch_client
from infrastructure.opensearch.mappings import DOCUMENT_INDEX
from opensearchpy.helpers import bulk

def index_chunk(
    tenant_id,
    document_id,
    content,
    embedding,
    metadata=None
):
    client = get_opensearch_client()

    chunk_id = str(uuid4())

    body = {
        "tenant_id": tenant_id,
        "document_id": str(document_id),
        "chunk_id": chunk_id,
        "content": content,
        "embedding": embedding,
        "metadata": metadata or {},
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    response = client.index(
        index=DOCUMENT_INDEX,
        id=chunk_id,
        body=body,
        refresh=True
    )

    return {
        "chunk_id": chunk_id,
        "result": response["result"]
    }


def bulk_index_chunks(chunks):
    client = get_opensearch_client()

    actions = []

    for chunk in chunks:
        chunk_id = str(uuid4())

        actions.append({
            "_index": DOCUMENT_INDEX,
            "_id": chunk_id,
            "_source": {
                "tenant_id": chunk["tenant_id"],
                "document_id": str(chunk["document_id"]),
                "chunk_id": chunk_id,
                "content": chunk["content"],
                "embedding": chunk["embedding"],
                "metadata": chunk.get("metadata", {}),
                "created_at": datetime.now(timezone.utc).isoformat()
            }
        })

    success_count, errors = bulk(
        client,
        actions,
        refresh=True,
        raise_on_error=False
    )

    return {
        "indexed_count": success_count,
        "errors": errors
    }
