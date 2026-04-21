from notification.models import Notification
from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.layers import get_channel_layer
import logging
logger = logging.getLogger(__name__)

def run():

    channel_layer = get_channel_layer()
    group_name = f"notification__2"
    try:
        async_to_sync(channel_layer.group_send)(
            group_name,
            {
                "type": "send_notification",
                "title": "title",
                "message": "message",
            },
        )
        print("working")
    except Exception as e:
        
        print("not working")