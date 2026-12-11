from django.urls import path
from .views import DocumentUploadView, DocumentListView, DocumentDeleteView

urlpatterns = [
    path('upload/', DocumentUploadView.as_view(), name='document_upload'),
    path('', DocumentListView.as_view(), name='document_list'),
    path('<int:document_id>/delete/', DocumentDeleteView.as_view(), name='document_delete'),
]