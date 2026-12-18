
from infrastructure.opensearch.searcher import get_document_chunks
from infrastructure.llm.groq_client import generate_answer


def summarize_documents(tenant_id, document_ids):
    chunks = get_document_chunks(tenant_id, document_ids)

    if not chunks:
        return {
            "summary": "No content found in the selected documents.",
            "sources": [],
        }

    sources = []
    chunk_groups = []

    for index, hit in enumerate(chunks, start=1):
        source = hit["_source"]
        label = f"S{index}"

        sources.append({
            "source": label,
            "document_id": source["document_id"],
            "chunk_id": source["chunk_id"],
            "chunk_index": source.get("metadata", {}).get("chunk_index"),
        })

        chunk_groups.append(
            f"[{label}]\n{source['content']}"
        )

    batch_size = 8
    partial_summaries = []

    for start in range(0, len(chunk_groups), batch_size):
        batch = "\n\n".join(
            chunk_groups[start:start + batch_size]
        )

        partial_summary = generate_answer(
            system_prompt=(
                "You are a document summarization assistant. "
                "Summarize only the supplied content. "
                "Preserve important facts, names, figures, and details. "
                "Do not invent information."
            ),
            user_prompt=f"Summarize this document content:\n\n{batch}",
        )

        partial_summaries.append(partial_summary)

    final_summary = generate_answer(
        system_prompt=(
            "You are KnowledgeMesh, a document summarization assistant. "
            "Combine the supplied partial summaries into one clear, "
            "well-structured summary. Remove repetition and preserve "
            "important information. Do not invent facts."
        ),
        user_prompt=(
            "Create the final summary from these partial summaries:\n\n"
            + "\n\n".join(partial_summaries)
        ),
    )

    return {
        "summary": final_summary,
        "sources": sources,
    }
