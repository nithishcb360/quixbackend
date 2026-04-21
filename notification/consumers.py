# your_app_name/consumers.py

import asyncio
import json

from asgiref.sync import sync_to_async
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework.authtoken.models import Token
from .models import Notification


class NotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        # check auth errors
        if self.is_error_exists():
            await self.accept()
            error = {
                'error': str(self.scope['error'])
            }
            await self.send(text_data=json.dumps(error))
            await self.close()

        user = self.scope.get("user", None)
        if not user:
            await self.close()
        else:
            self.group_name = f"notification_{self.scope['user'].id}"
            print(self.group_name)
            await self.channel_layer.group_add(self.group_name, self.channel_name)
            await self.accept()

    async def disconnect(self, close_code):
        user = self.scope["user"]
        if user:
            self.group_name = f"notification_{self.scope['user'].id}"
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def send_notification(self, event):
        title = event["title"]
        message = event["message"]
        print(event)
        await self.send(text_data=json.dumps({"title": title, "message": message}))

    def is_error_exists(self):
        """This checks if error exists during websockets"""
        return True if 'error' in self.scope else False

    @database_sync_to_async
    def mark_as_sent(self, obj):
        obj.is_sent = True
        obj.save()

