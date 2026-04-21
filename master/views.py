from django.contrib.auth.models import Group, Permission
from django.db.models import Q
from django.shortcuts import render
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.permissions import IsAdminUser
from rest_framework.pagination import PageNumberPagination


from master.models import Designation, Domain, Tenant, Tag
from master.serializers import (
    DesignationSerializer,
    DomainSerializer,
    TenantChoiceSerializer,
    TenantDetailSerializer,
    TenantListSerializer,
    TenantPutSerializer,
    TagListSerializer,
    TagDetailSerializer,
)
from standard.permissions import IsAuthenticatedAndMFAEnabled
from utils.core_api import BaseAPIView, DetailsBaseAPI, ListBaseAPI, ListCreateBaseAPI
from utils.custom_messages import ErrorMessage
from utils.decorators import check_permission, exception_handler

# Create your views here.


class DesignationListAPI(ListCreateBaseAPI):
    model_name = Designation
    list_serializer_class = DesignationSerializer
    serializer_class = DesignationSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)
    swagger_tags = ["Master"]

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="Retrieve all Designation records",
        responses={
            200: DesignationSerializer(many=True),
            500: "Unknown error occurred",
        },
    )
    @exception_handler()
    @check_permission("master.view_designation")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="Create Designation Instance",
        request_body=DesignationSerializer,
        responses={
            201: DesignationSerializer,
            400: "Bad syntax or invalid payload",
            500: "Unknown error occurred",
        },
    )
    @exception_handler()
    @check_permission("master.add_designation")
    def post(self, request, *args, **kwargs):

        return super().post(request, *args, **kwargs)


class DesignationDetailAPI(DetailsBaseAPI):
    model_name = Designation
    list_serializer_class = DesignationSerializer
    serializer_class = DesignationSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)
    swagger_tags = ["Master"]

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="Retrieve Designation Instance",
        responses={200: DesignationSerializer(), 500: "Unknown error occured"},
    )
    @check_permission("master.view_designation")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="Update Designation Instance",
        request_body=DesignationSerializer,
        responses={
            200: DesignationSerializer,
            400: "Bad syntax or invalid payload",
            500: "Unknown error occured",
        },
    )
    @check_permission("master.change_designation")
    def put(self, request, *args, **kwargs):
        return super().put(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="Delete Designation Instance",
        responses={204: "Deleted succesfully", 500: "Unknown error occured"},
    )
    @check_permission("master.delete_designation")
    def delete(self, request, *args, **kwargs):
        return super().delete(request, *args, **kwargs)


class DomainListAPI(ListCreateBaseAPI):
    model_name = Domain
    list_serializer_class = DomainSerializer
    serializer_class = DomainSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)
    swagger_tags = ["Master"]

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="Retrieve all Domain records",
        responses={200: DomainSerializer(many=True), 500: "Unknown error occurred"},
    )
    @exception_handler()
    @check_permission("master.view_domain")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="Create Domain Instance",
        request_body=DomainSerializer,
        responses={
            201: DomainSerializer,
            400: "Bad syntax or invalid payload",
            500: "Unknown error occurred",
        },
    )
    @exception_handler()
    @check_permission("master.add_domain")
    def post(self, request, *args, **kwargs):

        return super().post(request, *args, **kwargs)


class DomainDetailAPI(DetailsBaseAPI):
    model_name = Domain
    list_serializer_class = DomainSerializer
    serializer_class = DomainSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)
    swagger_tags = ["Master"]

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="Retrieve Domain Instance",
        responses={200: DomainSerializer(), 500: "Unknown error occured"},
    )
    @check_permission("master.view_domain")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="Update Domain Instance",
        request_body=DomainSerializer,
        responses={
            200: DomainSerializer,
            400: "Bad syntax or invalid payload",
            500: "Unknown error occured",
        },
    )
    @check_permission("master.change_domain")
    def put(self, request, *args, **kwargs):
        return super().put(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="Delete Domain Instance",
        responses={204: "Deleted succesfully", 500: "Unknown error occured"},
    )
    @check_permission("master.delete_domain")
    def delete(self, request, *args, **kwargs):
        return super().delete(request, *args, **kwargs)


class TenantChoiceAPI(ListBaseAPI):
    model_name = Tenant
    order_by_fields = ()
    related_fields = ()
    serializer_class = TenantChoiceSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)
    swagger_tags = [
        "Master",
    ]

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description=f"return list of all tenants records",
        responses={
            200: serializer_class,
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    @exception_handler()
    # @check_permission("org.view_department")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class TenantListAPI(ListCreateBaseAPI):
    model_name = Tenant
    list_serializer_class = TenantListSerializer
    serializer_class = TenantDetailSerializer
    select_related_fields = ("country",)
    order_by_fields = ("-id",)
    search_fields = "name"
    # tenant_field = "tenant"
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description=f"return list of all Tenant records",
        responses={
            200: TenantListSerializer(many=True),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("master.view_tenant")
    def get(self, request, *args, **kwargs):
        # return super().get(request, *args, **kwargs)
        search = request.query_params.get("search", "")
        page_size = request.query_params.get("page_size")
        query_filter = Q()
        # Filter By Tenant Slug
        
        if not request.user.is_superuser:
            if request.user.tenant:
                query_filter &= Q(**{"id": request.user.tenant.id})

        # Apply search filter if search_fields is defined
        if search and self.search_fields:
            for field in self.search_fields:
                query_filter &= Q(**{f"{field}__icontains": search})

        # For Dynamic Query Filter Query Filter
        if self.filter_query_keys:
            for query_key, filter_field in self.filter_query_keys:
                value = request.query_params.get(query_key, None)
                if value:
                    query_filter &= Q(**{f"{filter_field}": value})

        # For Dynamic Url Filter
        if self.filter_url_keys:
            for url_key, filter_field in self.filter_url_keys:
                value = kwargs.get(url_key, None)
                if value:
                    query_filter &= Q(**{f"{filter_field}": value})

        # 
        # if not user.groups.filter(
        #     name="hostadmin"
        # ).exists():
        print(query_filter)

        queryset = Tenant.objects.select_related("country").filter(query_filter).order_by(*self.order_by_fields)

        paginator = PageNumberPagination()
        if page_size and page_size == "all":
            paginator.page_size = queryset.count()
        elif page_size:
            paginator.page_size = page_size
        paginated_queryset = paginator.paginate_queryset(queryset, request)

        serializer = self.list_serializer_class(
            paginated_queryset, many=True, context={"request": request}
        )
        data = {
            "count": paginator.page.paginator.count,
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "results": serializer.data,
        }
        return self.success_response(
            data=data, message="Data retrieved successfully.", status=status.HTTP_200_OK
        )

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description=f"creates Tenant records",
        request_body=TenantDetailSerializer(),
        responses={
            201: TenantListSerializer(),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("master.view_tenant")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class TenantDetailAPI(DetailsBaseAPI):
    model_name = Tenant
    list_serializer_class = TenantListSerializer
    serializer_class = TenantPutSerializer
    select_related_fields = ("country",)
    order_by_fields = ("-id",)
    search_fields = "name"
    # tenant_field = "tenant"
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="",
        responses={200: TenantListSerializer(), 500: "Unknown error occured"},
    )
    @check_permission("master.view_tenant")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="",
        request_body=TenantPutSerializer(),
        responses={
            200: TenantListSerializer(),
            400: "Bad syntax or invalid payload",
            500: "Unknown error occured",
        },
    )
    @check_permission("master.change_tenant")
    def put(self, request, *args, **kwargs):
        return super().put(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="",
        responses={204: "Deleted succesfully", 500: "Unknown error occured"},
    )
    @check_permission("master.delete_tenant")
    def delete(self, request, *args, **kwargs):
        filter_kwargs = {**kwargs}
        tenant_id = getattr(request, "tenant_id", None)

        if self.tenant_field and tenant_id:
            filter_kwargs.update(
                {
                    f"{self.tenant_field}__id": tenant_id,
                }
            )
        # For Dynamic Url Params
        if self.filter_url_keys:
            for url_key, filter_field in self.filter_url_keys:
                value = kwargs.get(url_key, None)
                if value:
                    filter_kwargs.update({f"{filter_field}": value})

        try:
            obj = self.get_obj(Q(**filter_kwargs))
            sub_domain = obj.sub_domain
            obj.delete()
            # Delete all groups (users and tenant groups are automatically removed due to cascading relationships when deleting the tenant).
            Group.objects.filter(name__startswith=sub_domain).delete()
        except self.model_name.DoesNotExist:
            return self.failure_response(
                errors={"detail":"Record Not Found"},
                message=ErrorMessage.ITEM_NOT_FOUND,
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        return self.success_response(
            message="Data deleted successfully.",
            data=None,
            status=status.HTTP_200_OK,
        )


class TagListAPI(ListCreateBaseAPI):
    model_name = Tag
    list_serializer_class = TagListSerializer
    serializer_class = TagDetailSerializer
    select_related_fields = ("tenant", "parent")
    order_by_fields = ("-id",)
    search_fields = "title"
    tenant_field = "tenant"
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description=f"return list of all Tag records",
        responses={
            200: TagListSerializer(many=True),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("master.view_tag")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description=f"creates Tenant records",
        request_body=TagDetailSerializer(),
        responses={
            201: TagListSerializer(),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("master.view_tag")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class TagDetailAPI(DetailsBaseAPI):
    model_name = Tag
    list_serializer_class = TagListSerializer
    serializer_class = TagDetailSerializer
    select_related_fields = ("tenant",)
    order_by_fields = ("-id",)
    search_fields = "title"
    tenant_field = "tenant"
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="",
        responses={200: TagListSerializer(), 500: "Unknown error occured"},
    )
    @check_permission("master.view_tag")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="",
        request_body=TagDetailSerializer(),
        responses={
            200: TagListSerializer(),
            400: "Bad syntax or invalid payload",
            500: "Unknown error occured",
        },
    )
    @check_permission("master.change_tenant")
    def put(self, request, *args, **kwargs):
        return super().put(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Master Apis"],
        operation_description="",
        responses={204: "Deleted succesfully", 500: "Unknown error occured"},
    )
    @check_permission("master.delete_tag")
    def delete(self, request, *args, **kwargs):
        return super().delete(request, *args, **kwargs)
