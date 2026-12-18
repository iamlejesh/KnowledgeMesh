import tempfile
from pathlib import Path

from infrastructure.storage.supabase_storage import download_file
from ingestion.services.extractor import extract_text
from ingestion.services.cleaner import clean_text
from ingestion.services.chunker import chunk_text
from ingestion.services.embedding_service import generate_embeddings
from ingestion.services.indexing_service import index_document_chunks


def process_document(storage_path, tenant_id, document_id):
    with tempfile.TemporaryDirectory() as temp_dir:
        file_path = Path(temp_dir) / Path(storage_path).name

        download_file(storage_path, str(file_path))

        extracted_text = extract_text(file_path)
        cleaned_text = clean_text(extracted_text)

        if not cleaned_text:
            raise ValueError("No text could be extracted.")

        chunks = chunk_text(cleaned_text)
        embeddings = generate_embeddings(chunks)

        result = index_document_chunks(
            tenant_id=tenant_id,
            document_id=document_id,
            chunks=chunks,
            embeddings=embeddings,
        )

        return {
            "document_id": document_id,
            "tenant_id": tenant_id,
            "total_chunks": len(chunks),
            "indexed_result": result,
            "status": "completed",
        }
    