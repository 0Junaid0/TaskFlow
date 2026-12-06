from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import selectors, services
from .models import Notification
from .serializers import NotificationPreferenceSerializer, NotificationSerializer


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["notifications"],
        summary="List in-app notifications for the authenticated user",
        responses={200: NotificationSerializer(many=True)},
    )
    def get(self, request):
        is_read_param = request.query_params.get("is_read")
        is_read = None
        if is_read_param is not None:
            is_read = is_read_param.lower() in ("true", "1", "yes")
        qs = selectors.list_user_notifications(user=request.user, is_read=is_read)
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(qs, request)
        serializer = NotificationSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class NotificationUnreadCountView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["notifications"], summary="Get unread notification count")
    def get(self, request):
        return Response({"unread_count": selectors.count_unread_notifications(user=request.user)})


class NotificationMarkReadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["notifications"],
        summary="Mark a notification as read",
        request=None,
        responses={200: NotificationSerializer},
    )
    def post(self, request, notification_id):
        notification = get_object_or_404(
            Notification, id=notification_id, recipient=request.user
        )
        updated = services.mark_notification_read(notification=notification)
        return Response(NotificationSerializer(updated).data)


class NotificationMarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["notifications"], summary="Mark all notifications as read", request=None)
    def post(self, request):
        updated = services.mark_all_read(user=request.user)
        return Response({"marked_read": updated}, status=status.HTTP_200_OK)


class NotificationPreferenceView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["notifications"],
        summary="Retrieve notification preferences",
        responses={200: NotificationPreferenceSerializer},
    )
    def get(self, request):
        prefs = selectors.get_or_create_preferences(request.user)
        return Response(NotificationPreferenceSerializer(prefs).data)

    @extend_schema(
        tags=["notifications"],
        summary="Update notification preferences",
        request=NotificationPreferenceSerializer,
        responses={200: NotificationPreferenceSerializer},
    )
    def patch(self, request):
        serializer = NotificationPreferenceSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        prefs = services.update_preferences(user=request.user, data=serializer.validated_data)
        return Response(NotificationPreferenceSerializer(prefs).data)
