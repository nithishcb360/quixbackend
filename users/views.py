from collections import defaultdict

from django.contrib.auth.models import Group, Permission
from django.shortcuts import render
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status

from accounts.models import TenantGroup, User
from standard.permissions import IsAuthenticatedAndMFAEnabled
from utils.core_api import BaseAPIView, DetailsBaseAPI, ListCreateBaseAPI
from utils.decorators import check_permission
from utils.tenant_constants import CONTENT_TYPE_DISPLAY_NAME, tenant_model_names, tenant_exclude_permissions

from .serializers import (PermissionModalSerializer,
                          TenantGroupDetailSerializer,
                          TenantGroupListSerializer, TenantGroupPutSerializer,
                          UserListSerializer, UserPostSerializer,
                          UserPutSerializer)
from utils.custom_messages import ErrorMessage

# Create your views here.


class UserListAPI(ListCreateBaseAPI):
    model_name = User
    serializer_class = UserPostSerializer
    list_serializer_class = UserListSerializer
    select_related_fields = ("tenant",)
    prefetch_related_fields = ("groups",)
    order_by_fields = ("-id",)
    search_fields = ("name", "email")
    tenant_field = "tenant"
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Users Api"],
        operation_description=f"return list of all User records",
        responses={
            200: UserListSerializer(many=True),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("accounts.view_user")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Users Api"],
        operation_description=f"creates User records",
        request_body=UserPostSerializer(),
        responses={
            201: UserListSerializer(),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("accounts.add_user")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class UserDetailAPI(DetailsBaseAPI):
    model_name = User
    list_serializer_class = UserListSerializer
    serializer_class = UserPutSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)
    select_related_fields = ("tenant",)
    prefetch_related_fields = ("groups",)
    tenant_field = "tenant"

    @swagger_auto_schema(
        tags=["Users Api"],
        operation_description="",
        responses={200: UserListSerializer(),
                   400: "Bad syntax or invalid payload.",
                   500: "Unknown error occured"},
    )
    @check_permission("accounts.view_user")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Users Api"],
        operation_description="",
        request_body=UserPutSerializer(),
        responses={
            200: UserListSerializer(),
            400: "Bad syntax or invalid payload",
            500: "Unknown error occured",
        },
    )
    @check_permission("accounts.change_user")
    def put(self, request, *args, **kwargs):
        return super().put(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Users Api"],
        operation_description="",
        responses={204: "Deleted succesfully", 500: "Unknown error occured"},
    )
    @check_permission("accounts.delete_user")
    def delete(self, request, *args, **kwargs):
        return super().delete(request, *args, **kwargs)


class TenantGroupListAPI(ListCreateBaseAPI):
    model_name = TenantGroup
    list_serializer_class = TenantGroupListSerializer
    serializer_class = TenantGroupDetailSerializer
    select_related_fields = ("tenant", "group")
    prefetch_related_fields = ("group__permissions",)
    order_by_fields = ("-id",)
    search_fields = "name"
    tenant_field = "tenant"
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Users Api"],
        operation_description=f"return list of all User records",
        responses={
            200: TenantGroupListSerializer(many=True),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("accounts.view_tenantgroup")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Users Api"],
        operation_description=f"creates User records",
        request_body=TenantGroupDetailSerializer(),
        responses={
            201: TenantGroupListSerializer(),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("accounts.add_tenantgroup")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class TenantGroupDetailAPI(DetailsBaseAPI):
    model_name = TenantGroup
    list_serializer_class = TenantGroupListSerializer
    serializer_class = TenantGroupPutSerializer
    prefetch_related_fields = ("group__permissions",)
    select_related_fields = ("tenant", "group")
    order_by_fields = ("-id",)
    search_fields = "name"
    tenant_field = "tenant"
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Users Api"],
        operation_description="",
        responses={200: TenantGroupListSerializer(),400: "Bad syntax or invalid payload.", 500: "Unknown error occured"},
    )
    @check_permission("accounts.view_tenantgroup")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Users Api"],
        operation_description="",
        request_body=TenantGroupPutSerializer(),
        responses={
            200: TenantGroupListSerializer(),
            400: "Bad syntax or invalid payload",
            500: "Unknown error occured",
        },
    )
    @check_permission("accounts.change_tenantgroup")
    def put(self, request, *args, **kwargs):
        pk = kwargs.get("pk", None)
        # check admin-tenant group
        if not request.user.is_superuser:
            try:
                TenantGroup.objects.get(id=pk,is_admin_grp=True)
                return self.failure_response(
                    errors={"detail":"Admin role cannot be modified."},
                    message=ErrorMessage.VALIDATION_ERROR,
                    status=status.HTTP_400_BAD_REQUEST,
                )
            except TenantGroup.DoesNotExist:
                pass

        return super().put(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Users Api"],
        operation_description="",
        responses={204: "Deleted succesfully",
                   400: "Bad syntax or invalid payload.",
                    500: "Unknown error occured"},
    )
    @check_permission("accounts.delete_tenantgroup")
    def delete(self, request, *args, **kwargs):
        pk = kwargs.get("pk", None)
        # check admin-tenant group
        if not request.user.is_superuser:
            try:
                TenantGroup.objects.get(id=pk,is_admin_grp=True)
                return self.failure_response(
                    errors={"detail":"Admin role cannot be modified."},
                    message=ErrorMessage.VALIDATION_ERROR,
                    status=status.HTTP_400_BAD_REQUEST,
                )
            except TenantGroup.DoesNotExist:
                pass
        return super().delete(request, *args, **kwargs)


# Permssion api
class UserPermissionView(BaseAPIView):
    permission_classes = [IsAuthenticatedAndMFAEnabled]

    @swagger_auto_schema(
        tags=["Users Api"],
        responses={
            200: PermissionModalSerializer(many=True),
            400: "Bad Request",
            401: "Unauthorized",
            403: "Forbidden",
            404: "Not Found",
            500: "Internal Server Error",
        },
    )
    def get(self, *args, **kwargs):
        user_obj = self.request.user
        permissions = Permission.objects.select_related("content_type").filter(
            group__user=user_obj, content_type__model__in=tenant_model_names
        ).exclude(codename__in=tenant_exclude_permissions)

        data = defaultdict(list)
        for permission in permissions:
            module_name = CONTENT_TYPE_DISPLAY_NAME.get(permission.content_type.model,permission.content_type.model)
            data[module_name.title()].append(
                PermissionModalSerializer(permission).data
            )

        return self.success_response(
            data=data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )
