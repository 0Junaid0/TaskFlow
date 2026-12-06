from django.urls import path

from .consumers import NotificationRealtimeConsumer, ProjectRealtimeConsumer

websocket_urlpatterns = [
    path("ws/projects/<uuid:project_id>/", ProjectRealtimeConsumer.as_asgi()),
    path("ws/notifications/", NotificationRealtimeConsumer.as_asgi()),
]
