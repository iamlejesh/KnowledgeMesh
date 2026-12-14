
from infrastructure.opensearch.client import get_opensearch_client
from infrastructure.opensearch.mappings import (
    DOCUMENT_INDEX,
    DOCUMENT_MAPPING
)


def create_document_index():
    client = get_opensearch_client()

    if client.indices.exists(index=DOCUMENT_INDEX):
        print(f"Index '{DOCUMENT_INDEX}' already exists.")
        return

    client.indices.create(
        index=DOCUMENT_INDEX,
        body=DOCUMENT_MAPPING
    )

    print(f"Index '{DOCUMENT_INDEX}' created successfully.")


def check_document_index():
    client = get_opensearch_client()

    exists = client.indices.exists(index=DOCUMENT_INDEX)

    print(f"Index exists: {exists}")

    return exists
