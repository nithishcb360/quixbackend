import logging
from django.http import Http404

from django.db.models import Q
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView
from utils.custom_messages import ErrorMessage


from .decorators import exception_handler, transactional_handler
from .response import APIViewResponseMixin

logger = logging.getLogger(__name__)


class BaseAPIView(APIView, APIViewResponseMixin):
    """
    Create a base API view that combines APIView and APIViewResponseMixin
    Custom API View to handle all the common logic for all APIs
    """

    pass


def save_inline_models(instance, formset_data, args):
    main_mod = args.get("main_model")
    child_model = args.get("child_model")
    fk_fld = args.get("fk_fld")
    records_to_add = []
    for frm_dt in formset_data:
        can_delete = frm_dt.pop("can_delete")

        if not can_delete:
            dt_dict = frm_dt.copy()
            dt_dict.update({f"{fk_fld}": instance})
            records_to_add.append(child_model(**dt_dict))

    if records_to_add:
        child_model.objects.bulk_create(records_to_add)


def create_formset(form_data, formset_data, args):
    main_mod = args.get("main_model")
    child_model = args.get("child_model")
    fk_fld = args.get("fk_fld")

    main_ins = main_mod.objects.create(**form_data)
    save_inline_models(main_ins, formset_data, args)

    return main_ins


def update_inline_models(formset_data, args):
    main_mod = args.get("main_model")
    child_model = args.get("child_model")
    fk_fld = args.get("fk_fld")
    instance = args.get("instance")
    records_to_add = []
    for frm_dt in formset_data:

        can_delete = frm_dt.pop("can_delete", False)

        if "id" in frm_dt.keys():
            frm_dt_id = frm_dt.pop("id")
            if can_delete:
                child_model.objects.filter(id=frm_dt_id).delete()
            else:
                child_model.objects.filter(id=frm_dt_id).update(**frm_dt)

        else:
            dt_dict = frm_dt.copy()
            dt_dict.update({f"{fk_fld}": instance})
            records_to_add.append(child_model(**dt_dict))

    if records_to_add:
        child_model.objects.bulk_create(records_to_add)

    return instance


def update_formset(form_data, formset_data, args):
    main_mod = args.get("main_model")
    child_model = args.get("child_model")
    fk_fld = args.get("fk_fld")
    instance = args.get("instance")

    main_ins = main_mod.objects.filter(id=instance.id).update(**form_data)
    update_inline_models(formset_data, args)
    ins = main_mod.objects.get(id=instance.id)

    return ins


class ListBaseAPI(BaseAPIView):
    model_name = None
    order_by_fields = ()
    serializer_class = None
    list_serializer_class = None
    select_related_fields = ()
    prefetch_related_fields = ()
    tenant_field = None
    search_fields = ()
    filter_query_keys = []  # [("proj_id", "project__id")] -Dynamic Filter
    filter_url_keys = []  # [("proj_id", "project__id")] -Dynamic Filter
    permission_classes = (AllowAny,)

    @swagger_auto_schema(
        operation_description=f"return list of all {model_name} records",
        responses={
            200: serializer_class,
            500: "Something went wrong, Please contact administrator.!",
        },
    )
    @exception_handler()
    def get(self, request, *args, **kwargs):
        search = request.query_params.get("search", "")
        # Get filtered queryset
        queryset_manager = self.model_name.objects
        # Apply prefetch_related
        if self.prefetch_related_fields:
            queryset_manager = queryset_manager.prefetch_related(
                *self.prefetch_related_fields
            )

        # Apply select related
        if self.select_related_fields:
            queryset_manager = queryset_manager.select_related(
                *self.select_related_fields
            )

        filter_kwargs = {}
        # Filter By Tenant Slug
        tenant_id = getattr(request, "tenant_id", None)
        if tenant_id and self.tenant_field:
            # tenant_slug and tenant_field required for all users
            filter_kwargs.update({f"{self.tenant_field}__id": tenant_id})
        else:
            pass  # Admin

        query_filter = Q()
        # Apply search filter if search_fields is defined
        if search and self.search_fields:
            for field in self.search_fields:
                query_filter |= Q(**{f"{field}__icontains": search})

        # For Dynamic Query Filter Query Filter
        if self.filter_query_keys:
            for query_key, filter_field in self.filter_query_keys:
                value = request.query_params.get(query_key, None)
                if value:
                    query_filter |= Q(**{f"{filter_field}": value})

        # For Dynamic Url Filter
        if self.filter_url_keys:
            for url_key, filter_field in self.filter_url_keys:
                value = kwargs.get(url_key, None)
                if value:
                    query_filter |= Q(**{f"{filter_field}": value})

        queryset = queryset_manager.filter(query_filter, **filter_kwargs)

        if self.list_serializer_class:
            serializer = self.list_serializer_class(queryset, many=True)
        else:
            serializer = self.serializer_class(queryset, many=True)
        return self.success_response(
            data=serializer.data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )


class ListCreateBaseAPI(BaseAPIView):
    model_name = None
    order_by_fields = ()
    select_related_fields = ()
    prefetch_related_fields = ()
    serializer_class = None
    list_serializer_class = None
    permission_classes = (AllowAny,)
    tenant_field = None
    search_fields = ()
    filter_query_keys = []  # [("proj_id", "project__id")] -Dynamic Filter
    filter_url_keys = []  # [("proj_id", "project__id")] -Dynamic Filter
    paginator = PageNumberPagination()

    @swagger_auto_schema(
        operation_description=f"Return list of all {model_name} records",
        responses={
            200: serializer_class,
            500: "Something went wrong, Please contact administrator.!",
        },
    )
    @exception_handler()
    def get(self, request, *args, **kwargs):
        search = request.query_params.get("search", "")
        page_size = request.query_params.get("page_size")

        # Get filtered queryset
        queryset_manager = self.model_name.objects
        # Apply prefetch_related
        if self.prefetch_related_fields:
            queryset_manager = queryset_manager.prefetch_related(
                *self.prefetch_related_fields
            )

        # Apply select related
        if self.select_related_fields:
            queryset_manager = queryset_manager.select_related(
                *self.select_related_fields
            )

        # filter_kwargs = {}
        # # Filter By Tenant Slug
        # tenant_id = getattr(request, "tenant_id", None)

        # if tenant_id and self.tenant_field:
        #     # tenant_slug and tenant_field required for all users
        #     filter_kwargs.update({f"{self.tenant_field}__id": tenant_id})
        

        query_filter = Q()
        # Filter By Tenant Slug
        tenant_id = getattr(request, "tenant_id", None)

        if tenant_id and self.tenant_field:
            # tenant_slug and tenant_field required for all users
            query_filter &= Q(**{f"{self.tenant_field}__id": tenant_id})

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

        queryset = queryset_manager.filter(query_filter).order_by(*self.order_by_fields)
        paginator = PageNumberPagination()
        if page_size and page_size == "all":
            paginator.page_size = queryset.count()
        elif page_size:
            paginator.page_size = page_size
        paginated_queryset = paginator.paginate_queryset(queryset, request)

        if self.list_serializer_class:
            serializer = self.list_serializer_class(
                paginated_queryset, many=True, context={"request": request}
            )
        else:
            serializer = self.serializer_class(
                paginated_queryset, many=True, context={"request": request}
            )
        # return paginator.get_paginated_response(serializer.data)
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
        operation_description=f"Creates {model_name} records",
        responses={
            200: serializer_class,
            400: "Bad syntax or invalid payload.",
            500: "Something went wrong, Please contact administrator.!",
        },
    )
    @exception_handler()
    def post(self, request, *args, **kwargs):
        serializer = self.serializer_class(
            data=request.data,
            context={"request": request, "args": args, "kwargs": kwargs},
        )

        if not serializer.is_valid():
            return self.failure_response(
                errors=serializer.errors, status=status.HTTP_400_BAD_REQUEST
            )

        obj = serializer.save()
        # Use list_serializer_class if it exists, otherwise default serializer_class
        serializer_class = (
            self.list_serializer_class
            if self.list_serializer_class
            else self.serializer_class
        )
        return self.success_response(
            data=serializer_class(obj).data,
            message="Data added successfully.",
            status=status.HTTP_201_CREATED,
        )


class DetailsBaseAPI(BaseAPIView):
    model_name = None
    serializer_class = None
    select_related_fields = ()
    prefetch_related_fields = ()
    list_serializer_class = None
    permission_classes = (AllowAny,)
    tenant_field = None  # From Each View
    tenant_slug = None  # From Header
    filter_url_keys = []

    def get_obj(self, q_obj):
        obj = (
                self.model_name.objects.select_related(*self.select_related_fields)
                .prefetch_related(*self.prefetch_related_fields)
                .get(q_obj)
            ) 
        return obj

    @swagger_auto_schema(
        operation_description=f"returns {model_name} single instance",
        responses={200: serializer_class, 404: "Not found."},
    )
    @exception_handler()
    def get(self, request, *args, **kwargs):
        filter_kwargs = {**kwargs}
        
        # Check if user have permission to a specific tenant
        tenant_id = getattr(request, "tenant_id", None)
        if self.tenant_field and tenant_id:
            filter_kwargs.update(
                {
                    f"{self.tenant_field}__id": tenant_id,
                }
            )

        # For dynamic URL parameters other than pk, we will handle them here.
        if self.filter_url_keys:
            for url_key, filter_field in self.filter_url_keys:
                value = kwargs.get(url_key, None)
                if value:
                    filter_kwargs.update({f"{filter_field}": value})

        try:
            obj = self.get_obj(Q(**filter_kwargs))
        except self.model_name.DoesNotExist:
            return self.failure_response(
                errors={"detail":"Record Not Found"},
                message=ErrorMessage.ITEM_NOT_FOUND,
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        if self.list_serializer_class:
            serializer = self.list_serializer_class(obj)
        else:
            serializer = self.serializer_class(obj)
        return self.success_response(
            data=serializer.data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )

    @swagger_auto_schema(
        operation_description=f"Updates {model_name} instance",
        responses={
            200: serializer_class,
            400: "Bad syntax or invalid payload.",
            500: "Something went wrong, Please contact administrator.!",
            404: "Not found.",
        },
    )
    @exception_handler()
    def put(self, request, *args, **kwargs):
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
        # print(filter_kwargs)
                    
        try:
            obj = self.get_obj(Q(**filter_kwargs))
        except self.model_name.DoesNotExist:
            return self.failure_response(
                errors={"detail":"Record Not Found"},
                message=ErrorMessage.ITEM_NOT_FOUND,
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        serializer = self.serializer_class(
            obj, data=request.data, context={"request": request}
        )
        if not serializer.is_valid():
            return self.failure_response(
                errors=serializer.errors,
                message="Validation Error",
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer.save()
        obj.refresh_from_db()
        if self.list_serializer_class:
            serializer = self.list_serializer_class(obj)
        else:
            serializer = self.serializer_class(obj)
        return self.success_response(
            data=serializer.data,
            message="Data updated successfully.",
            status=status.HTTP_200_OK,
        )

    @swagger_auto_schema(
        operation_description=f"Deletes {model_name} instance",
        responses={204: "No Content", 404: "Not found."},
    )
    @exception_handler()
    @transactional_handler(msg="deleting api")
    def delete(self, request, *args, **kwargs):
        filter_kwargs = {**kwargs}
        tenant_id = getattr(request, "tenant_id", None)

        if self.tenant_field and tenant_id:
            filter_kwargs.update(
                {
                    f"{self.tenant_field}__id": tenant_id,
                }
            )

        try:
            obj = self.get_obj(Q(**filter_kwargs))
        except self.model_name.DoesNotExist:
            return self.failure_response(
                errors={"detail":"Record Not Found"},
                message=ErrorMessage.ITEM_NOT_FOUND,
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        obj.delete()
        return self.success_response(
            message="Data deleted successfully.",
            data=None,
            status=status.HTTP_200_OK,
        )
