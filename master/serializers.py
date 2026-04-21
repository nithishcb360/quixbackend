from datetime import datetime
from django.conf import settings
from django.contrib.auth.models import Group, Permission
from django.utils import timezone
from rest_framework import serializers
from slugify import slugify

from accounts.models import TenantGroup, User
from standard.serializers import CountryChoiceSerializer, UserChoiceSerializer
from standard.tasks import mvn_project_creation_job
from testapp.models import Project
from utils.common_utils import generate_hashkey
from utils.core_api import update_inline_models
from utils.decorators import transactional_handler
from utils.mail_utils import MailUtil
from utils.maven_utils import MavenProjectRemoteManager
from utils.tenant_constants import tenant_exclude_permissions, tenant_model_names
from .validators import sub_domain_validator

from .models import (
    Country,
    Designation,
    Domain,
    OrgLabel,
    OrgStatus,
    Plan,
    PlanFeature,
    Tenant,
    TenantLicenseInfo,
    TenantServerInfo,
    Tag,
)
from django.db import IntegrityError
from standard.serializers import TagChoiceSerializer


class TenantChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = (
            "id",
            "name",
            "sub_domain",
            "email",
        )


class TenantServerInfoSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantServerInfo
        fields = [
            "id",
            "install_type",
            "server_id",
            "server_host",
            "mac_address",
            "ip_address",
        ]
        extra_kwargs = {
            "ip_address": {"required": False},
            # "mac_address": {"required": True},
        }


class TenantLicenseInfoSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantLicenseInfo
        fields = [
            "id",
            "license_type",
            "no_of_users",
            "no_of_named_users",
            "no_of_concurrent_users",
            "expire_type",
            "expire_date",
        ]


class PlanFeatureSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanFeature
        fields = ["id", "name", "description"]


class PlanSerializer(serializers.ModelSerializer):
    features = PlanFeatureSerializer(many=True, read_only=True)

    class Meta:
        model = Plan
        fields = [
            "id",
            "title",
            "slug",
            "description",
            "base_price",
            "billing_cycle",
            "trial_period_days",
            "discount_percent",
            "discount_amt",
            "price",
            "status",
            "max_users",
            "max_projects",
            "features",
        ]

    @transactional_handler()
    def create(self, validated_data):
        validated_data["created"] = timezone.now()
        features = []
        if "features" in validated_data.keys():
            features = validated_data.pop("features")

        instance = super().create(validated_data)

        args = {
            "main_model": Plan,
            "child_model": PlanFeature,
            "fk_fld": "plan",
            "instance": instance,
        }

        instance = update_inline_models(features, args)
        return instance

    @transactional_handler()
    def update(self, instance, validated_data):
        validated_data["modified"] = timezone.now()
        features = []
        if "features" in validated_data.keys():
            features = validated_data.pop("features")
        instance = super().update(instance, validated_data)
        args = {
            "main_model": Plan,
            "child_model": PlanFeature,
            "fk_fld": "plan",
            "instance": instance,
        }

        instance = update_inline_models(features, args)
        return instance


class DomainSerializer(serializers.ModelSerializer):
    class Meta:
        model = Domain
        fields = ["id", "title", "description", "slug", "tenant", "created", "modified"]
        extra_kwargs = {
            "created": {"read_only": True},
            "modified": {"read_only": True},
            "slug": {"read_only": True},
        }


class DesignationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Designation
        fields = ["id", "title", "description", "slug", "tenant", "created", "modified"]
        extra_kwargs = {
            "created": {"read_only": True},
            "modified": {"read_only": True},
            "slug": {"read_only": True},
        }


class TenantListSerializer(serializers.ModelSerializer):
    tenant_admins = serializers.SerializerMethodField()
    country = CountryChoiceSerializer()
    server_info = serializers.SerializerMethodField()
    license_info = serializers.SerializerMethodField()
    # server_info = TenantServerInfoSerializer()
    # license_info = TenantLicenseInfoSerializer()

    class Meta:
        model = Tenant
        fields = "__all__"

    def get_license_info(self, obj):
        license_info = TenantLicenseInfo.objects.filter(tenant=obj).first()
        return TenantLicenseInfoSerializer(license_info).data

    def get_server_info(self, obj):
        server_info = TenantServerInfo.objects.filter(tenant=obj).first()
        return TenantServerInfoSerializer(server_info).data

    def get_tenant_admins(self, obj):
        tenant_admin_user = User.objects.filter(
            tenant=obj, groups__name=f"{obj.sub_domain}-admin"
        )
        return UserChoiceSerializer(tenant_admin_user, many=True).data


class TenantDetailSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(required=True)
    password = serializers.CharField(required=True)
    country = serializers.PrimaryKeyRelatedField(
        queryset=Country.objects.all(), required=False
    )
    server_info = TenantServerInfoSerializer(required=False)
    license_info = TenantLicenseInfoSerializer(required=False)
    sub_domain = serializers.CharField(validators=[sub_domain_validator])

    class Meta:
        model = Tenant
        fields = [
            "user_name",
            "password",
            "name",
            "sub_domain",
            "logo",
            "contact_no",
            "email",
            "mac_address",
            "ip_address",
            "address",
            "pincode",
            "city",
            "state",
            "country",
            "server_info",
            "license_info",
        ]
        extra_kwargs = {
            "name": {"required": True},
            "email": {"required": True},
            "sub_domain": {"required": True},
            "contact_no": {"required": False},
            "mac_address": {"required": False},
            "ip_address": {"required": False},
            "address": {"required": False},
            "pincode": {"required": False},
            "city": {"required": False},
            "state": {"required": False},
        }

    @transactional_handler()
    def create(self, validated_data):
        request = self.context.get("request")
        email = validated_data.get("email", None)
        user_name = validated_data.pop("user_name", None)
        password = validated_data.pop("password", None)
        server_info_data = validated_data.pop("server_info", {})
        license_info_data = validated_data.pop("license_info", {})

        try:
            instance = super().create(validated_data)
        except IntegrityError:
            raise serializers.ValidationError(
                {"sub_domain": ["Sub Domain Already Exists"]}
            )
        # Create Group - (subdomain-admin)
        group_obj = Group.objects.create(name=f"{instance.sub_domain}-admin")
        # Create Tenant Obj
        t_admin_permissions = Permission.objects.filter(
            content_type__model__in=tenant_model_names
        ).exclude(codename__in=tenant_exclude_permissions)

        group_obj.permissions.set(t_admin_permissions)
        group_obj.save()

        # Create Tenant Group - (admin)
        TenantGroup.objects.create(name="admin", group=group_obj, tenant=instance, is_admin_grp=True)

        try:
            # Create User
            user_obj = User.objects._create_user(
                name=user_name,
                email=email,
                password=password,
                tenant=instance,
                forceresetpassword=True,
            )
        except IntegrityError as e:
            raise serializers.ValidationError({"email": ["The email address you entered is already associated with an Tenant."]})

        user_obj.groups.add(group_obj)
        user_obj.save()
        mac_address = server_info_data.get("mac_address")
        ip_address = server_info_data.get("ip_address")
        if server_info_data:
            TenantServerInfo.objects.create(tenant=instance, **server_info_data)
        if license_info_data:
            no_of_license = license_info_data.get("no_of_users", 0)
            license_token = generate_hashkey(
                instance.sub_domain, mac_address, ip_address, no_of_license
            )
            license_info_data.update({"license_token": license_token})
            TenantLicenseInfo.objects.create(tenant=instance, **license_info_data)

       
        # Sent Password To Admin Email
        content = (
            f"Your admin credentials are as follows:\n\n"
            f"Email: {email}\n"
            f"Password: {password}\n\n"
            "Please use these credentials to log in to the admin panel."
        )

        MailUtil.send_plain_email(
            content=content,
            subject="Your Admin Account Credentials",
            to_list=[email],
        )
        def_proj = Project.objects.create(title="Default Project",tenant=instance,start_date=datetime.now())
        print("Initializing default project creation job")
        mvn_project_creation_job.delay(instance.name, def_proj.title, request.user.id)
        # mvn_proj = MavenProjectRemoteManager()
        # mvn_proj.generate_maven_project_on_remote(
        #     instance.name, def_proj.title
        # )
        print("Completed default project creation job")
        return instance


class TenantPutSerializer(serializers.ModelSerializer):
    country = serializers.PrimaryKeyRelatedField(
        queryset=Country.objects.all(), required=False
    )

    class Meta:
        model = Tenant
        fields = [
            "name",
            "logo",
            "contact_no",
            "mac_address",
            "ip_address",
            "address",
            "pincode",
            "city",
            "state",
            "country",
        ]
        extra_kwargs = {
            "name": {"read_only": True, "required": False},
            "contact_no": {"required": False},
            "mac_address": {"required": False},
            "ip_address": {"required": False},
            "address": {"required": False},
            "pincode": {"required": False},
            "city": {"required": False},
            "state": {"required": False},
        }

    @transactional_handler()
    def update(self, instance, validated_data):
        try:
            tenant_group_obj = TenantGroup.objects.select_related("group").get(
                tenant=instance, name="admin"
            )
        except TenantGroup.DoesNotExist:
            tenant_group_obj = TenantGroup.objects.create(tenant=instance, name="admin",is_admin_grp=True)
            group_obj = Group.objects.create(name=f"{instance.sub_domain}-admin")
            tenant_group_obj.group = group_obj
            tenant_group_obj.save()

        # Add Permission To Group
        # tenant_group_obj.group_obj.permissions.set(admin_permissions)
        # tenant_group_obj.group_obj.save()
        validated_data["name"] = instance.name

        return super().update(instance, validated_data)

    # def destroy(self, instance):
    #     User.objects.filter(
    #         tenant=instance
    #     ).delete()
    #     TenantGroup.objects.filter(tenant=instance).delete() #it will also delete groups
    #     return super().destroy(instance)


class TagListSerializer(serializers.ModelSerializer):
    parent = TagChoiceSerializer()
    tenant = TenantChoiceSerializer()

    class Meta:
        model = Tag
        fields = ("id","title","slug","description","parent","tenant")


class TagDetailSerializer(serializers.ModelSerializer):
    parent = serializers.PrimaryKeyRelatedField(
        queryset=Tag.objects.all(), required=False,allow_null=True
    )
   
    class Meta:
        model = Tag
        fields = [
            "title",
            "parent",
        ]
        extra_kwargs = {
            "title": {"required": True},
        }

    # make required false for update
    def get_fields(self):
        fields = super().get_fields()
        if self.instance is not None:
            optional_fields = ['title']  # Add fields you want to make optional here
            for field_name in optional_fields:
                if field_name in fields:
                    fields[field_name].required = False
        return fields

    def validate_title(self,value):
        request = self.context.get("request")
        tenant_id = getattr(request, "tenant_id", None)
        if self.instance:
            if Tag.objects.exclude(id=self.instance.id).filter(title__iexact=value,tenant_id=tenant_id).exists():
                raise serializers.ValidationError("Tag with this name already exist.")
        else:
            if Tag.objects.filter(title__iexact=value,tenant_id=tenant_id).exists():
                raise serializers.ValidationError("Tag with this name already exist.")
        
        return value

    @transactional_handler()
    def create(self, validated_data):
        request = self.context.get("request")
        tenant_id = getattr(request, "tenant_id", None)
        instance = super().create(validated_data)
        if tenant_id:
            instance.tenant_id = tenant_id
        instance.save()
        return instance

    @transactional_handler()
    def update(self, instance, validated_data):
        return super().update(instance, validated_data)
