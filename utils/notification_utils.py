from notification.models import Notification
from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.layers import get_channel_layer
import logging
logger = logging.getLogger(__name__)

def create_notification(user_id ,message ,title,type):
    Notification.objects.create(user_id=user_id, title=title, message=message, type=type)