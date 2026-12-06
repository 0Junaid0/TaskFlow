from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from apps.projects.models import Project
from apps.workspaces.models import WorkspaceMember

from .realtime import project_group_name, user_notifications_group_name


@database_sync_to_async
def _user_can_subscribe_project(user, project_id: str) -> bool:
    if not user or not user.is_authenticated:
        return False
    project = Project.objects.filter(id=project_id).only("workspace_id").first()
    if project is None:
        return False
    return WorkspaceMember.objects.filter(
        workspace_id=project.workspace_id,
        user=user,
    ).exists()


class ProjectRealtimeConsumer(AsyncJsonWebsocketConsumer):
    """Streams real-time task & comment events to authorized workspace members."""

    async def connect(self):
        self.project_id = str(self.scope["url_route"]["kwargs"]["project_id"])
        allowed = await _user_can_subscribe_project(self.scope.get("user"), self.project_id)
        if not allowed:
            await self.close(code=4403)
            return

        self.group_name = project_group_name(self.project_id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def realtime_event(self, event):
        await self.send_json({"event": event["event"], "payload": event["payload"]})


class NotificationRealtimeConsumer(AsyncJsonWebsocketConsumer):
    """Streams real-time in-app notifications to an authenticated user."""

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return

        self.group_name = user_notifications_group_name(user.id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def realtime_event(self, event):
        await self.send_json({"event": event["event"], "payload": event["payload"]})
