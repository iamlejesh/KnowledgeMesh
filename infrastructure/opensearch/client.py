
import os
from urllib.parse import urlparse

from dotenv import load_dotenv
from opensearchpy import OpenSearch

load_dotenv()


def get_opensearch_client():
    url = urlparse(os.getenv("OPENSEARCH_URI"))

    if not url.hostname:
        raise ValueError("OPENSEARCH_URI is missing or invalid")

    return OpenSearch(
        hosts=[{
            "host": url.hostname,
            "port": url.port or 443
        }],
        http_auth=(url.username, url.password),
        use_ssl=True,
        verify_certs=True
    )
