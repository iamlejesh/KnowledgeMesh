from django.urls import path
from ingestion.views import (
    start_ingestion,
    search_documents,
    hybrid_search_documents,
    ask_documents,
    stream_ask_documents
)
from ingestion.views import summarize_documents_view
urlpatterns = [
    path("start/", start_ingestion, name="start-ingestion"),
    path("search/", search_documents, name="search-documents"),
    path("hybrid-search/", hybrid_search_documents, name="hybrid-search"),
    path("ask/", ask_documents, name="ask-documents"),
    path("stream-ask/", stream_ask_documents, name="stream-ask-documents"),
    path("summarize/", summarize_documents_view, name="summarize-documents"),
]