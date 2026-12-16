
def chunk_text(text, chunk_size=500, overlap=50):
    if not text:
        return []

    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("Overlap must be non-negative and smaller than chunk size.")

    paragraphs = [
        paragraph.strip()
        for paragraph in text.split("\n")
        if paragraph.strip()
    ]

    chunks = []
    current_words = []

    for paragraph in paragraphs:
        paragraph_words = paragraph.split()

        # Split unusually long paragraphs into smaller pieces.
        if len(paragraph_words) > chunk_size:
            if current_words:
                chunks.append(" ".join(current_words))
                current_words = []

            start = 0
            while start < len(paragraph_words):
                piece = paragraph_words[start:start + chunk_size]
                chunks.append(" ".join(piece))
                start += chunk_size - overlap

            continue

        if len(current_words) + len(paragraph_words) > chunk_size:
            if current_words:
                chunks.append(" ".join(current_words))

                current_words = current_words[-overlap:] if overlap else []

        current_words.extend(paragraph_words)

    if current_words:
        chunks.append(" ".join(current_words))

    return chunks
