import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import Notification

logger = logging.getLogger(__name__)



@receiver(post_save, sender=Notification)
def notification_signal_handle(sender, instance, created, **kwargs):
    if created:
        channel_layer = get_channel_layer()
        user_id = instance.user_id
        group_name = f"notification_{user_id}"
        try:
            async_to_sync(channel_layer.group_send)(
                group_name,  # Group name for individual emp
                {
                    "type": "send_notification",
                    "title": instance.title,
                    "message": instance.message,
                },
            )
        except Exception as e:
            logger.error(
                f"Failed to sent notification for {user_id} ID {instance.title}: {e}"
            )
