from infrastructure.embeddings.embedder import embedder


def generate_embeddings(chunks):
    if not chunks:
        return []

    embeddings = embedder.embed(chunks)

    return embeddings.tolist()