from django.urls import path
from ingestion.views import (
    start_ingestion,
    search_documents,
    hybrid_search_documents,
    ask_documents,
)

urlpatterns = [
    path("start/", start_ingestion, name="start-ingestion"),
    path("search/", search_documents, name="search-documents"),
    path("hybrid-search/", hybrid_search_documents, name="hybrid-search"),
    path("ask/", ask_documents, name="ask-documents"),
]