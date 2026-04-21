from collections import defaultdict
import json
import time

from django.db.models import Q
from django.utils import timezone
from drf_yasg.utils import swagger_auto_schema
from django.conf import settings
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from standard.permissions import IsAuthenticatedAndMFAEnabled
from standard.tasks import process_generated_tests
from testapp.models import (
    AIModule,
    AIModuleScenario,
    Project,
    ProjectEnvVar,
    ProjectMember,
    TestCase,
    TestCaseEnv,
    TestCaseExecution,
    TestCaseInput,
)
from testapp.serializers import (
    AIModuleDetailSerializer,
    AIModuleGetSerializer,
    AIModuleListSerializer,
    AIModuleScenarioListSerializer,
    GroupedTestCaseSerializer,
    NewTestCaseDtlSerializer,
    NewTestInputDtlSerializer,
    NewTestInputPostSerializer,
    NewTestInputPutSerializer,
    ProjectAssigneeSerializer,
    ProjectChoiceSerializer,
    ProjectEnvVarSerializer,
    ProjectListSerializer,
    ProjectMemberListSerializer,
    ProjectMemberSerializer,
    ProjectSerializer,
    ProjectUpdateSerializer,
    TestCaseDetailSerializer,
    TestCaseEnvDetailSerializer,
    TestCaseEnvListSerializer,
    TestCaseListSerializer,
    TestCasePostSerializer,
    TestExecutionListSerializer,
    TestExecutionSerializer,
)
from utils.core_api import BaseAPIView, DetailsBaseAPI, ListBaseAPI, ListCreateBaseAPI
from utils.custom_messages import ErrorMessage
from utils.decorators import check_permission, exception_handler
from utils.karate_utils import (
    copy_remote_files_to_local,
    get_scenario_by_id,
    get_testscript_by_id,
    updated_generated_data_into_remote_files,
)
from utils.maven_utils import delete_maven_project
from utils.notification_utils import create_notification

# Create your views here.


class ProjectChoiceAPI(ListBaseAPI):
    model_name = Project
    order_by_fields = ()
    related_fields = ()
    serializer_class = ProjectChoiceSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"return list of all projects",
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


# TODO: project filter based on projecmember and end-date
class ProjectListAPI(ListCreateBaseAPI):
    model_name = Project
    list_serializer_class = ProjectListSerializer
    serializer_class = ProjectSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)
    tags = ["TestApp"]
    order_by_fields = ("-created",)
    tenant_field = "tenant"

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="Retrieve all Project records",
        responses={
            200: ProjectListSerializer(many=True),
            500: "Unknown error occurred",
        },
    )
    @exception_handler()
    @check_permission("testapp.view_project")
    def get(self, request, *args, **kwargs):
        search = request.query_params.get("search", "")
        page_size = request.query_params.get("page_size")
        query_filter = Q()
        # Filter By Tenant Slug
        tenant_id = getattr(request, "tenant_id", None)

        if tenant_id and self.tenant_field:
            # tenant_slug and tenant_field required for all users
            query_filter &= Q(**{f"{self.tenant_field}__id": tenant_id})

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
                    query_filter &= Q(**{f"{filter_field}": value})
        user = request.user
        # project assignee filter
        if not user.groups.filter(
            name__in=["hostadmin", f"{request.tenant_sub_domain}-admin"]
        ).exists():
            today = timezone.now()
            query_filter &= (
                Q(project_members__member_id=user.id)
                & Q(project_members__start_date__lte=today)
                & Q(project_members__end_date__gte=today)
            )

        queryset = Project.objects.filter(query_filter).order_by(*self.order_by_fields)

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
        tags=["Test Apis"],
        operation_description="Create Project Instance",
        request_body=ProjectSerializer,
        responses={
            201: ProjectListSerializer,
            400: "Bad syntax or invalid payload",
            500: "Unknown error occurred",
        },
    )
    @exception_handler()
    @check_permission("testapp.add_project")
    def post(self, request, *args, **kwargs):

        return super().post(request, *args, **kwargs)


class ProjectDetailAPI(DetailsBaseAPI):
    model_name = Project
    list_serializer_class = ProjectListSerializer
    serializer_class = ProjectUpdateSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)
    tenant_field = "tenant"

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="Retrieve Project Instance",
        responses={200: ProjectListSerializer(), 500: "Unknown error occured"},
    )
    @check_permission("testapp.view_project")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="Update Project Instance",
        request_body=ProjectUpdateSerializer,
        responses={
            200: ProjectListSerializer,
            400: "Bad syntax or invalid payload",
            500: "Unknown error occured",
        },
    )
    @check_permission("testapp.change_project")
    def put(self, request, *args, **kwargs):
        return super().put(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="Delete Project Instance",
        responses={204: "Deleted succesfully", 500: "Unknown error occured"},
    )
    @check_permission("testapp.delete_project")
    def delete(self, request, *args, **kwargs):
        filter_kwargs = {**kwargs}
        tenant_id = getattr(request, "tenant_id", None)

        if self.tenant_field and tenant_id:
            filter_kwargs.update(
                {
                    f"{self.tenant_field}__id": tenant_id,
                }
            )

        project = self.get_obj(Q(**filter_kwargs))
        project_name = project.title
        try:
            delete_maven_project(project)
            project.delete()
            create_notification(
                user_id=request.user.id,
                message=f"Project {project_name} Deleted Successfully.",
                title="Project Deleted Successfully",
                type="success",
            )
        except Exception as e:
            create_notification(
                user_id=request.user.id,
                message=f"Project {project_name} Deletion Failed",
                title="Project Deletion Failed",
                type="error",
            )
            return self.failure_response(
                message=ErrorMessage.UNABLE_TO_PROCESS,
                data=None,
                status=400,
            )
        return self.success_response(
            message="Data deleted successfully.",
            data=None,
            status=status.HTTP_200_OK,
        )

        # return super().delete(request, *args, **kwargs)


class ProjectMemberApi(BaseAPIView):
    permission_classes = (IsAuthenticatedAndMFAEnabled,)
    tags = ["Project"]

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"return list of all project member records, pass query param as project_id",
        responses={
            200: ProjectMemberSerializer(many=True),
            500: "Something went wrong, Please contact administrator.!",
        },
    )
    @exception_handler()
    @check_permission("testapp.assign_member")
    def get(self, request, *args, **kwargs):
        project = kwargs.get("pk")
        if not project:
            return Response({"details": "Missing parameter project_id."}, status=400)
        # project = get_object_or_404(Project,pk=project)
        tenant_id = getattr(request, "tenant_id", None)
        try:
            Project.objects.get(id=project, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        queryset = ProjectMember.objects.filter(project_id=project)

        serializer = ProjectMemberListSerializer(queryset, many=True)
        return self.success_response(
            data=serializer.data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"Project member assigning",
        request_body=ProjectAssigneeSerializer,
        responses={
            200: ProjectAssigneeSerializer(),
            400: "Bad syntax or invalid payload.",
            500: "Something went wrong, Please contact administrator.!",
            404: "Not found.",
        },
    )
    @exception_handler()
    @check_permission("testapp.assign_member")
    def post(self, request, *args, **kwargs):
        project = kwargs.get("pk")
        tenant_id = getattr(request, "tenant_id", None)
        try:
            Project.objects.get(id=project, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ProjectAssigneeSerializer(
            data=request.data,
            context={"request": request, "args": args, "kwargs": kwargs},
        )

        if serializer.is_valid():
            response_data = serializer.save()
            queryset = ProjectMember.objects.filter(project_id=project)
            lst_serializer = ProjectMemberSerializer(queryset, many=True)
            return self.success_response(
                data=lst_serializer.data,
                message="Data added successfully.",
                status=status.HTTP_201_CREATED,
            )
        return self.failure_response(
            errors=serializer.errors,
            message="Validation Error",
            status=status.HTTP_400_BAD_REQUEST,
        )


"""
Deprecated
class ProjectHeaderListAPI(ListCreateBaseAPI):
    model_name = ProjectHeader
    serializer_class = ProjectHeaderDetailSerializer
    list_serializer_class = ProjectHeaderListSerializer
    select_related_fields = (
        "project"
    )
    order_by_fields = ("-created",)
    search_fields = "key"
    tenant_field = "project__tenant"
    filter_query_keys = [("proj_id","project__id")]
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        operation_description=f"return list of all ProjectHeader Env records",
        responses={
            200: ProjectHeaderListSerializer(many=True),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.view_projectheader")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description=f"creates Project Header records",
        request_body=ProjectHeaderDetailSerializer(),
        responses={
            201: ProjectHeaderListSerializer(),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.change_projectheader")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)
"""


class TestCaseEnvListAPI(ListCreateBaseAPI):
    model_name = TestCaseEnv
    serializer_class = TestCaseEnvDetailSerializer
    list_serializer_class = TestCaseEnvListSerializer
    select_related_fields = (
        "project_id",
        "created_by",
        "updated_by",
        "project_id",
        "project_id__tenant",
    )
    order_by_fields = ("-created",)
    search_fields = "titile"
    tenant_field = "project_id__tenant"
    filter_url_keys = [("project_id", ("project_id__id"))]  # url parmas other than pk
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"return list of all TestCase Env records",
        responses={
            200: TestCaseEnvListSerializer(many=True),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.view_testcaseenv")
    def get(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"creates User records",
        request_body=TestCaseEnvDetailSerializer(),
        responses={
            201: TestCaseEnvListSerializer(),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.add_testcaseenv")
    def post(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        return super().post(request, *args, **kwargs)


class TestCaseEnvDetailAPI(DetailsBaseAPI):
    model_name = TestCaseEnv
    serializer_class = TestCaseEnvDetailSerializer
    list_serializer_class = TestCaseEnvListSerializer
    select_related_fields = (
        "project_id",
        "created_by",
        "updated_by",
        "project_id__tenant",
    )
    # prefetch_related_fields= ("testenvconfig_set", "headervalues_set" )
    order_by_fields = ("-created",)
    search_fields = "titile"
    tenant_field = "project_id__tenant"
    # filter_query_keys = [("proj_id", ("project_id__id"))]
    filter_url_keys = [("project_id", ("project_id__id"))]
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="",
        responses={200: TestCaseEnvListSerializer(), 500: "Unknown error occured"},
    )
    @check_permission("testapp.view_testcaseenv")
    def get(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="",
        request_body=TestCaseEnvDetailSerializer,
        responses={
            200: TestCaseEnvListSerializer(),
            400: "Bad syntax or invalid payload",
            500: "Unknown error occured",
        },
    )
    @check_permission("testapp.change_testcaseenv")
    def put(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        return super().put(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="",
        responses={204: "Deleted succesfully", 500: "Unknown error occured"},
    )
    @check_permission("testapp.delete_testcaseenv")
    def delete(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)

        try:
            proj_obj = Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )
        filter_kwargs = {**kwargs}
        tenant_id = getattr(request, "tenant_id", None)

        if self.tenant_field and tenant_id:
            filter_kwargs.update(
                {
                    f"{self.tenant_field}__id": tenant_id,
                }
            )

        env_obj = self.get_obj(Q(**filter_kwargs))
        project_name = proj_obj.title
        try:
            env_obj.delete()
            create_notification(
                user_id=request.user.id,
                message=f"Testcase Environment Deleted Successfully for {project_name}",
                title="Testcase Environment  Deleted Successfully",
                type="success",
            )
        except Exception as e:
            create_notification(
                user_id=request.user.id,
                message=f"Testcase Environment Deletion Failed for {project_name}",
                title="Testcase Environment Deletion Failed",
                type="error",
            )
            return self.failure_response(
                message=ErrorMessage.UNABLE_TO_PROCESS,
                data=None,
                status=400,
            )
        return self.success_response(
            message="Data deleted successfully.",
            data=None,
            status=status.HTTP_200_OK,
        )


class TestCaseListAPI(ListCreateBaseAPI):
    model_name = TestCase
    serializer_class = TestCaseDetailSerializer
    list_serializer_class = TestCaseListSerializer
    select_related_fields = (
        "project",
        "created_by",
        "updated_by",
        "test_status",
        "testcase_environment_id",
        "priority_id",
        "domain",
        "tag",
    )
    order_by_fields = ("-created",)
    search_fields = "title"
    tenant_field = "project__tenant"
    filter_query_keys = [("method", "method__iexact"), ("name", "testcasename__iexact")]
    filter_url_keys = [("project_id", ("project__id"))]  # other than pk
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"return list of all TestCase  records",
        responses={
            200: TestCaseListSerializer(many=True),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.view_testcase")
    def get(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"creates Test Cases",
        request_body=TestCaseDetailSerializer(),
        responses={
            201: TestCaseListSerializer(),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.change_testcase")
    def post(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        return super().post(request, *args, **kwargs)


class TestCaseDetailAPI(DetailsBaseAPI):
    model_name = TestCase
    serializer_class = TestCaseDetailSerializer
    list_serializer_class = TestCaseListSerializer
    select_related_fields = (
        "project",
        "created_by",
        "updated_by",
        "test_status",
        "testcase_environment_id",
        "priority_id",
        "domain",
        "tag",
    )
    order_by_fields = ("-created",)
    search_fields = "title"
    tenant_field = "project__tenant"
    filter_url_keys = [("project_id", ("project__id"))]  # other than pk
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="",
        responses={200: TestCaseListSerializer(), 500: "Unknown error occured"},
    )
    @check_permission("testapp.view_testcase")
    def get(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="",
        request_body=TestCaseDetailSerializer,
        responses={
            200: TestCaseListSerializer(),
            400: "Bad syntax or invalid payload",
            500: "Unknown error occured",
        },
    )
    @check_permission("testapp.change_testcase")
    def put(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )
        return super().put(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="",
        responses={204: "Deleted succesfully", 500: "Unknown error occured"},
    )
    @check_permission("testapp.delete_testcase")
    def delete(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )
        return super().delete(request, *args, **kwargs)


class TestExecution(BaseAPIView):
    permission_classes = (IsAuthenticatedAndMFAEnabled,)
    tags = (["Test Apis"],)
    order_by_fields = ("-start_date",)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"return list of all execution records, pass query param as project_id",
        responses={
            200: TestExecutionListSerializer(many=True),
            500: "Something went wrong, Please contact administrator.!",
        },
    )
    @exception_handler()
    @check_permission("testapp.view_testcaseexecution")
    def get(self, request, *args, **kwargs):
        project = kwargs.get("project_id")
        if not project:
            return Response(
                {"details": "Missing query parameter project_id."}, status=400
            )
        # project = get_object_or_404(Project, pk=project)
        tenant_id = getattr(request, "tenant_id", None)
        try:
            Project.objects.get(id=project, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        queryset = (
            TestCaseExecution.objects.filter(
                env_id__project_id=project, on_demand=False
            )
            .order_by(*self.order_by_fields)
            .select_related("env_id", "project")
            .prefetch_related(
                "tags",
            )
        )

        serializer = TestExecutionListSerializer(queryset, many=True)
        return self.success_response(
            data=serializer.data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"API for Executing TestCases",
        request_body=TestExecutionSerializer,
        responses={
            200: TestExecutionListSerializer(),
            400: "Bad syntax or invalid payload.",
            500: "Something went wrong, Please contact administrator.!",
            404: "Not found.",
        },
    )
    @exception_handler()
    @check_permission("testapp.run automation")
    def post(self, request, *args, **kwargs):
        project = kwargs.get("project_id")
        # company_ids = getattr(request, "company_ids", [])
        tenant_id = getattr(request, "tenant_id", None)
        try:
            Project.objects.get(id=project, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )
        data = request.data.copy()
        tags = data.get("tags", [])
        data.update({"project_id": project, "tags": tags if tags else []})

        serializer = TestExecutionSerializer(
            data=data,
            context={"request": request, "args": args, "kwargs": kwargs},
        )

        if serializer.is_valid():
            instance = serializer.save()
            time.sleep(20)
            return self.success_response(
                data=TestExecutionListSerializer(instance).data,
                message="Data added successfully.",
                status=status.HTTP_201_CREATED,
            )
        return self.failure_response(
            errors=serializer.errors,
            message="Validation Error",
            status=status.HTTP_400_BAD_REQUEST,
        )


class AIModuleListAPI(ListCreateBaseAPI):
    model_name = AIModule
    serializer_class = AIModuleDetailSerializer
    list_serializer_class = AIModuleListSerializer
    select_related_fields = (
        "approved_by",
        "domain",
    )
    prefetch_related_fields = ("scenarios",)
    order_by_fields = ("-created",)
    search_fields = "title"
    tenant_field = "tenant"
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"return list of all AiModules  records",
        responses={
            200: AIModuleListSerializer(many=True),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.view_aimodule")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"creates AIModules",
        request_body=AIModuleDetailSerializer(),
        responses={
            201: AIModuleListSerializer(),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.add_aimodule")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class AIModuleDetailAPI(DetailsBaseAPI):
    model_name = AIModule
    serializer_class = AIModuleDetailSerializer
    list_serializer_class = AIModuleListSerializer
    select_related_fields = (
        "approved_by",
        "domain",
    )
    order_by_fields = ("-created",)
    search_fields = "title"
    tenant_field = "tenant"
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="",
        responses={200: AIModuleListSerializer(), 500: "Unknown error occured"},
    )
    @check_permission("testapp.view_aimodule")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="",
        request_body=AIModuleDetailSerializer,
        responses={
            200: AIModuleListSerializer(),
            400: "Bad syntax or invalid payload",
            500: "Unknown error occured",
        },
    )
    @check_permission("testapp.change_aimodule")
    def put(self, request, *args, **kwargs):
        return super().put(request, *args, **kwargs)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="",
        responses={204: "Deleted succesfully", 500: "Unknown error occured"},
    )
    @check_permission("testapp.delete_aimodule")
    def delete(self, request, *args, **kwargs):
        return super().delete(request, *args, **kwargs)


class AIModuleGetAPI(ListCreateBaseAPI):
    model_name = AIModule
    list_serializer_class = AIModuleGetSerializer
    select_related_fields = (
        "approved_by",
        "domain",
    )
    order_by_fields = ("-created",)
    filter_query_keys = [("domain_id", "domain__id")]
    search_fields = "title"
    tenant_field = "tenant"
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"return list of all AiModules  records",
        responses={
            200: AIModuleGetSerializer(many=True),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.view_aimodule")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(auto_schema=None)
    def post(self, request, *args, **kwargs):
        return None


class AIModuleScenarioGetAPI(ListCreateBaseAPI):
    model_name = AIModuleScenario
    list_serializer_class = AIModuleScenarioListSerializer
    select_related_fields = ("approved_by", "created_by", "updated_by", "module")
    order_by_fields = ("-created",)
    search_fields = "prompt"
    tenant_field = "module__tenant"
    # filter_url_keys = [("module_id", "module_id")]
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"return list of all AIModule Scenarios  records",
        responses={
            200: AIModuleScenarioListSerializer(many=True),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.view_aimodulescenario")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @swagger_auto_schema(auto_schema=None)
    def post(self, request, *args, **kwargs):
        return None


class ProjectEnvVarView(ListCreateBaseAPI):
    model_name = ProjectEnvVar
    serializer_class = ProjectEnvVarSerializer
    list_serializer_class = ProjectEnvVarSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"api for searching project env config key records",
        responses={
            200: ProjectEnvVarSerializer(many=True),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.view_testcaseenv")
    def get(self, request, *args, **kwargs):
        key = request.query_params.get("key")
        if not key:
            return self.failure_response(
                message="Please provide a search query using the 'key' parameter.",
                data=[],
                errors={"key": ["query parameter is missing."]},
                status=status.HTTP_404_NOT_FOUND,
            )
        project_id = kwargs.get("project_id")
        tenant_id = getattr(request, "tenant_id", None)
        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        proj_vars = self.model_name.objects.filter(
            key__icontains=key, project_id=project_id, project__tenant_id=tenant_id
        )
        serializer = self.serializer_class(proj_vars, many=True)
        message = (
            f"Found {proj_vars.count()} record(s) matching your search for '{key}'."
            if proj_vars
            else f"No records found matching your search for '{key}'"
        )
        return self.success_response(
            message=message,
            data=serializer.data,
            status=status.HTTP_200_OK,
        )

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"Creates an project env config key",
        request_body=ProjectEnvVarSerializer(),
        responses={
            200: ProjectEnvVarSerializer(many=True),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.add_testcaseenv")
    def post(self, request, *args, **kwargs):
        project_id = kwargs.get("project_id")
        tenant_id = getattr(request, "tenant_id", None)
        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )
        return super().post(request, *args, **kwargs)


class GroupedTestCaseList(BaseAPIView):
    model_name = TestCase
    serializer_class = GroupedTestCaseSerializer
    list_serializer_class = GroupedTestCaseSerializer
    select_related_fields = (
        "project",
        "tag",
    )
    order_by_fields = ("-created",)
    search_fields = "title"
    tenant_field = "project__tenant"
    filter_query_keys = [("method", "method__iexact"), ("name", "testcasename__iexact")]
    filter_url_keys = [("project_id", ("project__id"))]  # other than pk
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"return list of all TestCase  records",
        responses={
            200: GroupedTestCaseSerializer(many=True),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.view_testcase")
    def get(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)
        page_size = request.query_params.get("page_size")

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )
        queryset = (
            TestCase.objects.select_related("tag")
            .filter(project__tenant_id=tenant_id, project_id=project_id)
            .order_by(*self.order_by_fields)
        )
        paginator = PageNumberPagination()
        grouped_data = defaultdict(list)
        for testcase in queryset:
            serialized = GroupedTestCaseSerializer(testcase).data
            grouped_data[testcase.tag.title].append(serialized)

        if page_size and page_size == "all":
            paginator.page_size = len(grouped_data)
        elif page_size:
            paginator.page_size = page_size
        paginated_queryset = paginator.paginate_queryset(
            list(grouped_data.items()), request
        )

        response_data = {
            "test_count": queryset.count(),
            "count": len(grouped_data),
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "results": dict(paginated_queryset),
        }

        return self.success_response(
            data=response_data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"creates User records",
        request_body=TestCasePostSerializer(),
        responses={
            201: NewTestCaseDtlSerializer(),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.add_testcaseenv")
    def post(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = TestCasePostSerializer(
            data=request.data,
            context={"request": request, "args": args, "kwargs": kwargs},
        )

        if not serializer.is_valid():
            return self.failure_response(
                errors=serializer.errors, status=status.HTTP_400_BAD_REQUEST
            )

        obj = serializer.save()
        return self.success_response(
            data=NewTestCaseDtlSerializer(obj).data,
            message="Data added successfully.",
            status=status.HTTP_201_CREATED,
        )


class GroupedTestInputList(BaseAPIView):
    model_name = TestCaseInput
    serializer_class = NewTestInputPostSerializer
    list_serializer_class = NewTestInputDtlSerializer
    order_by_fields = ("-title",)
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"return list of all TestCase  records",
        responses={
            200: NewTestInputDtlSerializer(many=True),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.view_testcase")
    def get(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        project_id = kwargs.get("project_id", None)
        testid = kwargs.get("test_id", None)
        tenant_id = getattr(request, "tenant_id", None)
        page_size = request.query_params.get("page_size")

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            TestCase.objects.get(id=testid, project_id=project_id)
        except TestCase.DoesNotExist:
            return self.failure_response(
                errors={"test_id": ["Test Case does not exist."]},
                message=ErrorMessage.TESTCASE_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )
        ordering = request.query_params.get("ordering", "id")
        allowed_ordering = {"id", "-id", "title", "-title"}
        if ordering not in allowed_ordering:
            ordering = "id"
        queryset = (
            TestCaseInput.objects.select_related("testcase")
            .filter(testcase_id=testid, testcase__project_id=project_id)
            .order_by(ordering)
        )
        paginator = PageNumberPagination()
        if page_size and page_size == "all":
            paginator.page_size = queryset.count()
        elif page_size:
            paginator.page_size = page_size
        paginated_queryset = paginator.paginate_queryset(queryset, request)

        response_data = {
            "count": queryset.count(),
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "results": self.list_serializer_class(paginated_queryset, many=True).data,
        }

        return self.success_response(
            data=response_data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"creates User records",
        request_body=NewTestInputPostSerializer(),
        responses={
            201: NewTestInputDtlSerializer(),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.add_testcaseenv")
    def post(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        testid = kwargs.get("test_id", None)
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            TestCase.objects.get(id=testid, project_id=project_id)
        except TestCase.DoesNotExist:
            return self.failure_response(
                errors={"test_id": ["Test Case does not exist."]},
                message=ErrorMessage.TESTCASE_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = NewTestInputPostSerializer(
            data=request.data,
            context={"request": request, "args": args, "kwargs": kwargs},
        )

        if not serializer.is_valid():
            return self.failure_response(
                errors=serializer.errors, status=status.HTTP_400_BAD_REQUEST
            )

        obj = serializer.save()
        return self.success_response(
            data=NewTestInputDtlSerializer(obj).data,
            message="Data added successfully.",
            status=status.HTTP_201_CREATED,
        )


class GroupedTestInputDetail(BaseAPIView):
    model_name = TestCaseInput
    serializer_class = NewTestInputPutSerializer
    list_serializer_class = NewTestInputDtlSerializer
    order_by_fields = ("-title",)
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"return list of all TestCase  records",
        responses={
            200: NewTestInputDtlSerializer(many=True),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.view_testcase")
    def get(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        project_id = kwargs.get("project_id", None)
        id = kwargs.get("pk", None)
        testid = kwargs.get("test_id", None)
        tenant_id = getattr(request, "tenant_id", None)
        page_size = request.query_params.get("page_size")

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            TestCase.objects.get(id=testid, project_id=project_id)
        except TestCase.DoesNotExist:
            return self.failure_response(
                errors={"test_id": ["Test Case does not exist."]},
                message=ErrorMessage.TESTCASE_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            test_input = TestCaseInput.objects.get(
                id=id, testcase_id=testid, testcase__project_id=project_id
            )
        except TestCaseInput.DoesNotExist:
            return self.failure_response(
                errors={"detail": "Record Not Found"},
                message=ErrorMessage.ITEM_NOT_FOUND,
                status=status.HTTP_400_BAD_REQUEST,
            )

        return self.success_response(
            data=self.list_serializer_class(test_input).data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"creates User records",
        request_body=NewTestInputPutSerializer(),
        responses={
            201: NewTestInputDtlSerializer(),
            400: "Bad syntax or invalid payload.",
            500: "Unknown error occured.",
        },
    )
    @check_permission("testapp.add_testcaseenv")
    def put(self, request, *args, **kwargs):
        # For Check Project Exist in this tenant
        id = kwargs.get("pk", None)
        testid = kwargs.get("test_id", None)
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            TestCase.objects.get(id=testid, project_id=project_id)
        except TestCase.DoesNotExist:
            return self.failure_response(
                errors={"test_id": ["Test Case does not exist."]},
                message=ErrorMessage.TESTCASE_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            obj = TestCaseInput.objects.get(testcase_id=testid, id=id)
        except TestCaseInput.DoesNotExist:
            return self.failure_response(
                errors={"detail": "Record Not Found"},
                message=ErrorMessage.ITEM_NOT_FOUND,
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = NewTestInputPutSerializer(
            obj,
            data=request.data,
            context={"request": request, "args": args, "kwargs": kwargs},
        )

        if not serializer.is_valid():
            return self.failure_response(
                errors=serializer.errors, status=status.HTTP_400_BAD_REQUEST
            )

        obj = serializer.save()
        # obj.refresh_from_db()

        return self.success_response(
            data=NewTestInputDtlSerializer(obj).data,
            message="Data added successfully.",
            status=status.HTTP_201_CREATED,
        )


from django.http import JsonResponse


class FetchTestScript(BaseAPIView):
    permission_classes = (IsAuthenticatedAndMFAEnabled,)
    tags = ["Test Apis"]

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"return test script",
        responses={
            200: """{}""",
            500: "Something went wrong, Please contact administrator.!",
        },
    )
    @exception_handler()
    @check_permission("testapp.view_testcase")
    def get(self, request, *args, **kwargs):
        project_id = kwargs.get("project_id")
        test_id = kwargs.get("pk")
        if not project_id:
            return Response({"details": "Missing parameter project_id."}, status=400)

        tenant_id = getattr(request, "tenant_id", None)
        try:
            project_ins = Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            test_case = TestCase.objects.get(id=test_id, project_id=project_id)
        except TestCase.DoesNotExist:
            return self.failure_response(
                errors={"pk": ["Test Case does not exist."]},
                message=ErrorMessage.TESTCASE_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        feature_name = test_case.tag.slug
        file_path = copy_remote_files_to_local(project_ins, feature_name)
        # scenario = get_scenario_by_id(file_path, test_id)
        scenario = get_testscript_by_id(file_path, test_id)
        if not scenario:
            return self.failure_response(
                errors={"error": ["Script does not exist."]},
                message="Script does not exist.",
                status=status.HTTP_404_NOT_FOUND,
            )
        return JsonResponse(
            {
                "message": "Data retrieved successfully.",
                "status": status.HTTP_200_OK,
                "data": scenario,
            },
            json_dumps_params={"ensure_ascii": False},
        )

        # return self.success_response(
        #     data=scenario,
        #     message="Data retrieved successfully.",
        #     status=status.HTTP_200_OK,
        # )


import requests


def prepare_postman_item(test_case):
    item_url = {
        "raw": test_case.additional_param.get("path"),
        "host": [test_case.additional_param.get("base_host")],
        "path": [test_case.additional_param.get("folder_name")],
    }
    if test_case.method == "get":
        item_url.update({"query": [test_case.additional_param.get("params", {})]})
    else:
        item_url.update({"body": [test_case.additional_param.get("request", {})]})

    item = {
        "name": test_case.testcasename,
        "request": {
            "method": test_case.method.upper(),
            "header": [test_case.additional_param.get("header", {})],
            "url": item_url,
        },
        "response": [],
    }
    return {"postman_item": {"item": [item]}}


class GenerateTests(BaseAPIView):
    permission_classes = (IsAuthenticatedAndMFAEnabled,)
    tags = ["Test Apis"]

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description=f"Generates Test Cases",
        responses={
            200: """{}""",
            500: "Something went wrong, Please contact administrator.!",
        },
    )
    @exception_handler()
    @check_permission("testapp.view_testcase")
    def get(self, request, *args, **kwargs):
        project_id = kwargs.get("project_id")
        test_id = kwargs.get("pk")
        if not project_id:
            return Response({"details": "Missing parameter project_id."}, status=400)

        tenant_id = getattr(request, "tenant_id", None)
        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            test_case = TestCase.objects.get(id=test_id, project_id=project_id)
        except TestCase.DoesNotExist:
            return self.failure_response(
                errors={"pk": ["Test Case does not exist."]},
                message=ErrorMessage.TESTCASE_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )

        fastapi_url = settings.GENERATE_TEST_ENDPOINT
        if not settings.GENERATE_TEST_ENDPOINT:
            return self.failure_response(
                errors={
                    "error": ["Missing GENERATE_TEST_ENDPOINT env config variable."]
                },
                message="Missing GENERATE_TEST_ENDPOINT env config variable.",
                status=status.HTTP_404_NOT_FOUND,
            )
        payload = {}
        if test_case.tool_type == "swagger":
            swagger_response = requests.get(test_case.source)
            swagger_content = swagger_response.json()
            payload = {
                "method": test_case.method.upper(),
                "path": test_case.additional_param.get("path_wo_base_url"),
                "swagger": swagger_content if swagger_content else {},
            }
        elif test_case.tool_type == "postman":
            payload = {
                # "method":test_case.method.upper(),
                # "path":test_case.additional_param.get("path_wo_base_url"),
                "postman_item": prepare_postman_item(test_case)
            }
        elif test_case.tool_type == "imported":
            payload = {
                # "method":test_case.method.upper(),
                # "path":test_case.additional_param.get("path_wo_base_url"),
                # "existing_test_cases":{},
                "csv_item": prepare_postman_item(test_case)
            }
        else:
            return self.failure_response(
                errors={
                    "error": ["Unable to generate test cases - Invalid tool type."]
                },
                message="Unable to generate test cases - Invalid tool type.",
                status=status.HTTP_404_NOT_FOUND,
            )

        response = requests.post(fastapi_url, json=payload)
        # print(response.status_code, "code")

        try:
            # response = requests.post(fastapi_url, json=payload)
            response.raise_for_status()
            data = response.json()
            test_input_dt = data.get("test_cases", [])
            for gen_dt in test_input_dt:
                req_body = gen_dt.get("input_json", {})
                add_params = {
                    "path": test_case.additional_param.get("path"),
                    "request": req_body,
                    "status_code": gen_dt.get("expected_status_code", 200),
                }
                if test_case.method.lower() == "get":
                    add_params.update({"params": req_body})
                else:
                    add_params.update({"request": req_body})
                update_remote = False
                try:
                    test_input = TestCaseInput.objects.get(
                        testcase=test_case, title__iexact=gen_dt.get("description")
                    )
                    test_input.req_body = req_body
                    test_input.additional_param = add_params
                    test_input.save()
                    update_remote = True
                except TestCaseInput.DoesNotExist:
                    TestCaseInput.objects.create(
                        testcase=test_case,
                        title=gen_dt.get("description"),
                        test_type=gen_dt.get("type"),
                        req_body=req_body,
                        additional_param=add_params,
                    )
                    update_remote = True
                except Exception as e:
                    print(e, "error")

            if update_remote:
                # test_inputs = TestCaseInput.objects.filter(testcase=test_case)
                # updated_generated_data_into_remote_files(test_case,test_inputs)
                process_generated_tests.delay(test_id, request.user.id)

            return JsonResponse(
                {
                    "message": "Test cases generated successfully.",
                    "status": status.HTTP_200_OK,
                    "data": data,
                },
                json_dumps_params={"ensure_ascii": False},
            )
        except requests.RequestException as e:
            # return JsonResponse({"error": str(e)}, status=500)
            err = json.loads(response.text)
            return self.failure_response(
                # errors={"error": ["Script does not exist."]},
                errors={"error": [err.get("detail")]},
                message="Failed to generate test cases.",
                status=status.HTTP_404_NOT_FOUND,
            )
