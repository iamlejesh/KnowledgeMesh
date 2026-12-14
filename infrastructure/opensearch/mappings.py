
DOCUMENT_INDEX = "knowledgemesh_documents"

DOCUMENT_MAPPING = {
    "settings": {
        "index": {
            "knn": True
        }
    },
    "mappings": {
        "properties": {
            "tenant_id": {
                "type": "integer"
            },
            "document_id": {
                "type": "keyword"
            },
            "chunk_id": {
                "type": "keyword"
            },
            "content": {
                "type": "text"
            },
            "embedding": {
                "type": "knn_vector",
                "dimension": 384,
                "method": {
                    "name": "hnsw",
                    "space_type": "cosinesimil",
                    "engine": "lucene"
                }
            },
            "metadata": {
                "type": "object",
                "enabled": True
            },
            "created_at": {
                "type": "date"
            }
        }
    }
}
