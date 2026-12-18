from django.urls import path
from .views import DocumentAskView, DocumentUploadView, DocumentListView, DocumentDeleteView
from .views import DocumentStatusUpdateView
from .views import DocumentStreamAskView
from .views import DocumentSummarizeView
urlpatterns = [
    path('upload/', DocumentUploadView.as_view(), name='document_upload'),
    path('', DocumentListView.as_view(), name='document_list'),
    path('<int:document_id>/delete/', DocumentDeleteView.as_view(), name='document_delete'),
    path("status/update/",DocumentStatusUpdateView.as_view(),name="document-status-update"),
    path("ask/", DocumentAskView.as_view(), name="document-ask"),
    path("stream-ask/", DocumentStreamAskView.as_view(), name="document-stream-ask"),
    path("summarize/", DocumentSummarizeView.as_view(), name="document-summarize"),
]