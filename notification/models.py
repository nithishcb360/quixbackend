from django.db import models
from django_extensions.db.models import TimeStampedModel, TitleDescriptionModel
from accounts.models import User


# Create your models here.
class Notification(TitleDescriptionModel):
    NOTIFICATION_CHOICES = (
        ("success", "Success"),
        ("error", "Error"),
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notifications",
        blank=True,
        null=True,
    )
    type = models.CharField(
        choices=NOTIFICATION_CHOICES, max_length=30, blank=True, null=True
    )
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_sent = models.BooleanField(default=False)
    is_read = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"

    def __str__(self):
        return self.title
