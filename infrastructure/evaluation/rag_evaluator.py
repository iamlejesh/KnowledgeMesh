
def evaluate_retrieval(results, relevant_chunk_ids, k=5):
    relevant_chunk_ids = set(relevant_chunk_ids)

    retrieved_ids = [
        hit["_source"]["chunk_id"]
        for hit in results[:k]
    ]

    relevant_retrieved = [
        chunk_id
        for chunk_id in retrieved_ids
        if chunk_id in relevant_chunk_ids
    ]

    precision = len(relevant_retrieved) / k if k else 0

    recall = (
        len(relevant_retrieved) / len(relevant_chunk_ids)
        if relevant_chunk_ids else 0
    )

    reciprocal_rank = 0

    for rank, chunk_id in enumerate(retrieved_ids, start=1):
        if chunk_id in relevant_chunk_ids:
            reciprocal_rank = 1 / rank
            break

    return {
        "precision_at_k": precision,
        "recall_at_k": recall,
        "mrr": reciprocal_rank,
        "retrieved_chunks": len(retrieved_ids),
        "relevant_chunks_found": len(relevant_retrieved),
    }
