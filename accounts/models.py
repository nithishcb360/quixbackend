import uuid

from django.contrib.auth.models import AbstractUser, BaseUserManager, Group
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.urls import reverse
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _
from rest_framework.authtoken.models import Token

from master.models import Tenant

# Create your models here.


class UserManager(BaseUserManager):
    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        user = self._create_user(email, password, **extra_fields)
        group, _ = Group.objects.get_or_create(name="hostadmin")
        user.groups.clear()
        user.groups.add(group)
        user.save()

        return user

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("The Email field must be set")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user


class User(AbstractUser):
    id = models.AutoField(primary_key=True, editable=False)
    # id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant, blank=True, null=True, related_name="+", on_delete=models.CASCADE
    )
    name = models.CharField(_("Name of User"), blank=True, max_length=255)
    first_name = None
    last_name = None
    username = None
    email = models.EmailField(unique=True)
    forceresetpassword = models.BooleanField(default=False)
    is_mfa_enabled = models.BooleanField(default=False)
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    def __str__(self):
        return self.email

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        db_table = "user"

        permissions = [
            ("delete mfa device", "Can Delete Mfa Device"),
        ]


class CustomToken(Token):
    is_mfa_completed = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Token"
        verbose_name_plural = "tokens"
        db_table = "token"


# UserOtp
class UserOtp(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="user_otp")
    otp = models.CharField(max_length=128, null=True)
    otp_created_at = models.DateTimeField(null=True)

    class Meta:
        verbose_name = "UserOtp"
        verbose_name_plural = "UserOtps"
        db_table = "user_otp"
        indexes = [
            models.Index(fields=["user"]),
        ]


@receiver(post_save, sender=User)
def create_auth_token(sender, instance=None, created=False, **kwargs):
    if created:
        UserOtp.objects.create(user=instance)
        CustomToken.objects.create(user=instance)


class TenantGroup(models.Model):
    name = models.CharField(max_length=255)
    tenant = models.ForeignKey(Tenant, related_name="groups", on_delete=models.CASCADE)
    group = models.OneToOneField(Group, on_delete=models.CASCADE)
    is_admin_grp = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.name} - {self.tenant.name}"

    class Meta:
        verbose_name = "TenantGroup"
        verbose_name_plural = "TenantGroups"
        db_table = "tenant_group"
        constraints = [
            models.UniqueConstraint(
                fields=["name", "tenant"], name="name_tenant_unique"
            ),
        ]

    def assign_plan_permissions(self, plan):
        for feature in plan.features.all():
            permission = feature.create_permissions()
            self.group.permissions.add(permission)
