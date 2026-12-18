
from django.urls import path

from .views import (
    add_message,
    create_conversation,
    get_conversation,
    list_conversations,
    send_message,
    stream_message,
)

urlpatterns = [
    path("conversations/", create_conversation),
    path("conversations/list/", list_conversations),
    path("conversations/<int:conversation_id>/", get_conversation),
    path("conversations/<int:conversation_id>/messages/", add_message),
    path("conversations/<int:conversation_id>/ask/", send_message),
    path(
        "conversations/<int:conversation_id>/stream/",
        stream_message,
        name="stream_message",
    ),
]
