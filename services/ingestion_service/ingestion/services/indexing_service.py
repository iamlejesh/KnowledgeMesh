from infrastructure.opensearch.indexer import bulk_index_chunks


def index_document_chunks(
    tenant_id,
    document_id,
    chunks,
    embeddings,
):
    if len(chunks) != len(embeddings):
        raise ValueError("Chunks and embeddings count must match.")

    documents = []

    for index, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
        documents.append({
            "tenant_id": tenant_id,
            "document_id": str(document_id),
            "chunk_id": f"{document_id}_{index}",
            "content": chunk,
            "embedding": embedding,
            "metadata": {
                "chunk_index": index,
            },
        })

    return bulk_index_chunks(documents)