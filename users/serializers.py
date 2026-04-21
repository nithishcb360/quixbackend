from django.contrib.auth.models import Group, Permission
from django.db import transaction
from rest_framework import serializers

from accounts.models import TenantGroup, User
from master.models import Tenant
from utils.decorators import transactional_handler
from utils.mail_utils import MailUtil
from standard.serializers import TenantGroupChoiceSerializer

class GroupModalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Group
        fields = [
            "id",
            "name",
        ]


class TenantModalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = ["id", "name", "sub_domain"]


class UserListSerializer(serializers.ModelSerializer):
    tenant = TenantModalSerializer()
    tenant_groups = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "name",
            "email",
            "email",
            "tenant",
            "tenant_groups",
            "is_active",
            "forceresetpassword",
            "is_mfa_enabled",
        ]

    def get_tenant_groups(self,obj):
        user_groups = obj.groups.all().values_list("name", flat=True)
        tenant_groups = TenantGroup.objects.filter(
            group__name__in=user_groups
        ).first()
        return TenantGroupChoiceSerializer(tenant_groups).data


class UserPostSerializer(serializers.ModelSerializer):
    tenant_groups = serializers.PrimaryKeyRelatedField(
        queryset=TenantGroup.objects.all(),required=True
    )
    password = serializers.CharField(write_only=True, required=True)

    class Meta:
        model = User
        fields = [
            "name",
            "email",
            "tenant_groups",
            "password",
            "is_active",
            "forceresetpassword",
        ]

        extra_kwargs = {
            "name": {"required": True},
            "email": {"required": True},
            "is_active": {"required": False},
            "forceresetpassword": {"required": False},
        }

    def validate_tenant_groups(self,tenant_groups):
        if not tenant_groups:
            raise serializers.ValidationError({"tenant_groups":["This field is required."]})
        return tenant_groups
    

    @transactional_handler()
    def create(self, validated_data):
        request = self.context.get("request")
        password = validated_data.get("password", None)
        tenant_groups = validated_data.pop("tenant_groups", {})
        # Create User
        # validated_data["forceresetpassword"]=True
        user_obj = User.objects._create_user(**validated_data)
        tenant_id = getattr(request, "tenant_id", None)
        if tenant_id:
            user_obj.tenant_id = tenant_id

        if tenant_groups:
            # Find group ids based on tenant_group_ids
            groups = Group.objects.filter(
                tenantgroup__tenant_id=tenant_id, tenantgroup=tenant_groups
            ).values_list("id", flat=True)
            # group_ids =
            user_obj.groups.set(groups)
        user_obj.save()

        # Sent Password To Email
        content = (
            f"Your password is {password}. Please use it to log in to your account."
        )
        MailUtil.send_plain_email(
            content=content,
            subject="Your Password",
            to_list=[user_obj.email],
        )
        return user_obj


class UserPutSerializer(serializers.ModelSerializer):
    tenant_groups = serializers.PrimaryKeyRelatedField(
        queryset=TenantGroup.objects.all(), required=False
    )

    class Meta:
        model = User
        fields = [
            "name",
            "email",
            "tenant_groups",
            "is_active",
            "forceresetpassword",
        ]

        extra_kwargs = {
            "name": {"required": False},
            "email": {"required": False},
            "is_active": {"required": False},
            "forceresetpassword": {"required": False},
        }

    @transactional_handler()
    def update(self, instance, validated_data):
        request = self.context.get("request")
        tenant_groups = validated_data.pop("tenant_groups", [])

        tenant_id = getattr(request, "tenant_id", None)
        if tenant_groups:
            # Find group ids based on tenant_group_ids
            groups = Group.objects.filter(
                tenantgroup__tenant_id=tenant_id, tenantgroup=tenant_groups
            ).values_list("id", flat=True)
            instance.groups.clear()
            instance.groups.add(*list(groups))

        return super().update(instance, validated_data)


class TenantGroupListSerializer(serializers.ModelSerializer):
    tenant = TenantModalSerializer()
    # group = GroupModalSerializer()
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = TenantGroup
        fields = ["id", "name", "is_admin_grp", "tenant", "permissions"]

    def get_permissions(self, obj):
        permissions = obj.group.permissions.all()
        return PermissionModalSerializer(permissions, many=True).data


class TenantGroupDetailSerializer(serializers.ModelSerializer):
    permissions = serializers.PrimaryKeyRelatedField(
        queryset=Permission.objects.all(), many=True, required=False
    )

    # phase filter needed
    # def __init__(self, *args, **kwargs):
    #     super().__init__(*args, **kwargs)
    #     request = self.context.get("request")
    #     tenant_id = getattr(request, "tenant_id", None)
    #     if tenant_id:
    #         self.fields["permissions"].queryset = Permission.objects.filter(
    #             group__tenantgroup__tenant_id=tenant_id
    #         )

    class Meta:
        model = TenantGroup
        fields = ["name", "permissions"]
        extra_kwargs = {"name": {"required": True}}

    def validate(self, data):
        request = self.context.get("request")
        name = data.get("name", None)
        tenant_id = getattr(request, "tenant_id", None)
        if TenantGroup.objects.filter(name=name,tenant_id=tenant_id).exists():
            raise serializers.ValidationError(
                {"name": "User Role with this name already exists."}
            )
        if Group.objects.filter(name=f"{request.tenant_sub_domain}-{name}").exists():
            raise serializers.ValidationError(
                {"name": "User Role with this name already exists."}
            )
        return data

    @transactional_handler()
    def create(self, validated_data):
        request = self.context.get("request")
        name = validated_data.get("name", None)
        permissions = validated_data.pop("permissions", [])
        # Create Group
        group_obj = Group.objects.create(name=f"{request.tenant_sub_domain}-{name}")
        tenant_id = getattr(request, "tenant_id", None)
        # Create Tenant Group
        tenant_group_obj = TenantGroup.objects.create(
            name=name, group=group_obj, tenant_id=tenant_id
        )
        if permissions:
            permissions_ids = [p.pk for p in permissions]
            tenant_admin_permissions = Permission.objects.filter(
                group__name=f"{request.tenant_sub_domain}-admin",
            ).values_list("id", flat=True)

            permissions_not_matching = set(permissions_ids) - set(
                tenant_admin_permissions
            )
            if permissions_not_matching:
                raise serializers.ValidationError(
                    {
                        "permissions": [f"Permission Ids {permissions_not_matching} not Found"]
                    }
                )

            group_obj.permissions.set(list(permissions))
        group_obj.save()

        return tenant_group_obj


class TenantGroupPutSerializer(serializers.ModelSerializer):
    permissions = serializers.PrimaryKeyRelatedField(
        queryset=Permission.objects.all(), many=True, required=False
    )

    class Meta:
        model = TenantGroup
        fields = ["name", "permissions"]
        extra_kwargs = {"name": {"required": False}}

    def validate(self, data):
        name = data.get("name", None)
        request = self.context.get("request")
        tenant_id = getattr(request, "tenant_id", None)

        if TenantGroup.objects.filter(name=name,tenant_id=tenant_id).exclude(id=self.instance.id).exists():
            raise serializers.ValidationError(
                {"name": "User Role with this name already exists."}
            )
        return data

    @transactional_handler()
    def update(self, instance, validated_data):
        request = self.context.get("request")
        name = validated_data.get("name", None)
        permissions = validated_data.pop("permissions", [])
        if name:
            instance.name = name
            instance.group.name = f"{request.tenant_sub_domain}-{name}"

        if permissions:
            permissions_ids = [p.pk for p in permissions]
            tenant_admin_permissions = Permission.objects.filter(
                group__name=f"{request.tenant_sub_domain}-admin",
            ).values_list("id", flat=True)

            permissions_not_matching = set(permissions_ids) - set(
                tenant_admin_permissions
            )
            if permissions_not_matching:
                raise serializers.ValidationError(
                    {
                        "permissions": f"Permission Ids {permissions_not_matching} not Found"
                    }
                )

            instance.group.permissions.set(permissions)
        instance.save()
        instance.group.save()

        return instance


class PermissionModalSerializer(serializers.ModelSerializer):
    operation = serializers.SerializerMethodField()
    class Meta:
        model = Permission
        fields = ["id", "name", "codename", "operation"]

    def get_operation(self,obj):
        operation = obj.codename.split('_')[0]
        return operation
