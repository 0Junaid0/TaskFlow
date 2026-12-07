from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import User


@database_sync_to_async
def _get_user_from_token(raw_token: str):
    try:
        access = AccessToken(raw_token)
        user_id = access.get("user_id")
        if not user_id:
            return AnonymousUser()
        user = User.objects.filter(id=user_id, is_active=True, is_suspended=False).first()
        return user or AnonymousUser()
    except TokenError:
        return AnonymousUser()


class JWTAuthMiddleware(BaseMiddleware):
    """Authenticate Django Channels WebSocket connections via ?token=<jwt>."""

    async def __call__(self, scope, receive, send):
        query_string = scope.get("query_string", b"").decode("utf-8")
        params = parse_qs(query_string)
        raw_token = (params.get("token") or [None])[0]
        if raw_token:
            scope["user"] = await _get_user_from_token(raw_token)
        else:
            scope["user"] = AnonymousUser()
        return await super().__call__(scope, receive, send)
