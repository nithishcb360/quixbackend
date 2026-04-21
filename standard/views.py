from collections import defaultdict

from django.db.models import Count, Q
from django.db.models.functions import TruncMonth
from django.utils import timezone
from drf_yasg.utils import swagger_auto_schema
from rest_framework import serializers, status

from accounts.models import TenantGroup, User
from master.models import (Country, Designation, Domain, OrgStatus, Platform,
                           Priority, Tag)
from standard.permissions import IsAuthenticatedAndMFAEnabled
from testapp.models import (Project, ProjectHeader, TestCase, TestCaseEnv,
                            TestCaseExecution, TestCaseInput)
from utils.core_api import BaseAPIView, ListBaseAPI
from utils.custom_messages import ErrorMessage, SuccessMessage
from utils.decorators import check_permission, exception_handler

from .serializers import (ChoiceCommonGetSerializer, CountryChoiceSerializer,
                          DesignationChoiceSerializer, DomainChoiceSerializer,
                          OrgStatusChoiceSerializer, PlatformChoiceSerializer,
                          PriorityChoiceSerializer, ProjectChoiceSerializer1,
                          ProjectHeaderChoiceSerializer, TagChoiceSerializer,
                          TenantGroupChoiceSerializer,
                          TestCaseEnvChoiceSerializer, UserChoiceSerializer)

# Create your views here.


class UserChoiceAPI(ListBaseAPI):
    model_name = User
    order_by_fields = ("-id",)
    related_fields = ()
    tenant_field = "tenant"  # required
    serializer_class = UserChoiceSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Common Apis"],
        operation_description=f"return list of all users",
        responses={
            200: serializer_class,
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    # @check_permission("accounts.view_user")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class ProjectChoiceAPI(BaseAPIView):
    serializer_class = ProjectChoiceSerializer1
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Common Apis"],
        operation_description=f"return list of all projects",
        responses={
            200: serializer_class,
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    # @check_permission("testapp.view_project")
    def get(self, request, *args, **kwargs):
        user = request.user
        query_filter = Q()
        # Filter By Tenant Slug
        tenant_id = getattr(request, "tenant_id", None)
        if tenant_id:
            query_filter &= Q(**{f"tenant__id": tenant_id})

        # project assignee filter
        if not user.groups.filter(
            name__in=["hostadmin", f"{request.tenant_sub_domain}-admin"]
        ).exists():
            today = timezone.now()
            query_filter &= (
                Q(project_members__member_id=user.id) &
                Q(project_members__start_date__lte=today) &
                (Q(project_members__end_date__gte=today) | Q(project_members__end_date__isnull=True))
            )

        queryset = Project.objects.filter(query_filter).order_by("-id")

        serializer = self.serializer_class(queryset, many=True)
        return self.success_response(
            data=serializer.data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )


class TagChoiceAPI(BaseAPIView):
    serializer_class = TagChoiceSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Common Apis"],
        query_serializer=ChoiceCommonGetSerializer,
        operation_description=f"return list of all tags",
        responses={
            200: serializer_class,
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    # @check_permission("master.view_tag")
    def get(self, request, *args, **kwargs):
        # print(request.tenant_id)
        # Phase 1 - retrive master choices and current tenant choices
        get_serializer = ChoiceCommonGetSerializer(data=self.request.GET)
        if not get_serializer.is_valid():
            return self.failure_response(
                errors=get_serializer.errors,
                message=ErrorMessage.VALIDATION_ERROR,
                status=status.HTTP_400_BAD_REQUEST,
            )
        project_id = kwargs.get("project_id", None)
        query_filter = Q()
        # Filter By Tenant Slug
        tenant_id = getattr(request, "tenant_id", None)
        if tenant_id:
            query_filter &= Q(**{f"project__tenant__id": tenant_id})

        if project_id:
            query_filter &= Q(**{f"project_id": project_id})
        queryset = Tag.objects.filter(query_filter).order_by("-id")

        serializer = self.serializer_class(queryset, many=True)
        return self.success_response(
            data=serializer.data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )


class TestCaseEnvChoiceAPI(BaseAPIView):
    serializer_class = TestCaseEnvChoiceSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Common Apis"],
        operation_description=f"return list of all Test Case Envs",
        responses={
            200: serializer_class,
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    # @check_permission("testapp.view_testcase")
    def get(self, request, *args, **kwargs):
        project_id = kwargs.get("project_id", None)
        query_filter = Q()
        # Filter By Tenant Slug
        tenant_id = getattr(request, "tenant_id", None)
        if tenant_id:
            query_filter &= Q(**{f"project_id__tenant__id": tenant_id})

        if project_id:
            query_filter &= Q(**{f"project_id_id": project_id})
        queryset = TestCaseEnv.objects.filter(query_filter).order_by("-id")

        serializer = self.serializer_class(queryset, many=True)
        return self.success_response(
            data=serializer.data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )


class DomainChoiceAPI(BaseAPIView):
    serializer_class = DomainChoiceSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Common Apis"],
        query_serializer=ChoiceCommonGetSerializer,
        operation_description=f"return list of all Domains",
        responses={
            200: serializer_class,
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    # @check_permission("master.view_domain")
    def get(self, request, *args, **kwargs):
        # Phase 1 - retrive master choices and current tenant choices
        get_serializer = ChoiceCommonGetSerializer(data=self.request.GET)
        if not get_serializer.is_valid():
            return self.failure_response(
                errors=get_serializer.errors,
                message=ErrorMessage.VALIDATION_ERROR,
                status=status.HTTP_400_BAD_REQUEST,
            )
        master = get_serializer.validated_data.get("master")
        tenant_id = getattr(request, "tenant_id", None)

        query_filter = Q()
        # Apply search filter if search_fields is defined
        if tenant_id:
            query_filter |= Q(**{f"tenant__id": tenant_id})

        if master:
            query_filter |= Q(tenant__isnull=True)

        queryset = Domain.objects.filter(query_filter)

        serializer = self.serializer_class(queryset, many=True)
        return self.success_response(
            data=serializer.data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )


class PriorityChoiceAPI(BaseAPIView):
    serializer_class = PriorityChoiceSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Common Apis"],
        query_serializer=ChoiceCommonGetSerializer,
        operation_description=f"return list of all Prioritys",
        responses={
            200: serializer_class,
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    # @check_permission("master.view_priority")
    def get(self, request, *args, **kwargs):
        # Phase 1 - retrive master choices and current tenant choices
        get_serializer = ChoiceCommonGetSerializer(data=self.request.GET)
        if not get_serializer.is_valid():
            return self.failure_response(
                errors=get_serializer.errors,
                message=ErrorMessage.VALIDATION_ERROR,
                status=status.HTTP_400_BAD_REQUEST,
            )
        master = get_serializer.validated_data.get("master")
        tenant_id = getattr(request, "tenant_id", None)

        query_filter = Q()
        # Apply search filter if search_fields is defined
        if tenant_id:
            query_filter |= Q(**{f"tenant__id": tenant_id})

        if master:
            query_filter |= Q(tenant__isnull=True)

        queryset = Priority.objects.filter(query_filter)

        serializer = self.serializer_class(queryset, many=True)
        return self.success_response(
            data=serializer.data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )


class OrgStatusChoiceAPI(BaseAPIView):
    serializer_class = OrgStatusChoiceSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Common Apis"],
        operation_description=f"return list of all OrgStatus",
        responses={
            200: serializer_class,
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    # @check_permission("master.view_orgstatus")
    def get(self, request, *args, **kwargs):
        # Phase 1 - retrive master choices and current tenant choices
        # Filter By Tenant Slug
        tenant_id = getattr(request, "tenant_id", None)

        query_filter = Q(tenant__isnull=True)  # master data
        # Apply search filter if search_fields is defined
        if tenant_id:
            query_filter |= Q(**{f"tenant__id": tenant_id})

        queryset = OrgStatus.objects.filter(query_filter)

        serializer = self.serializer_class(queryset, many=True)
        return self.success_response(
            data=serializer.data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )


class CountryChoiceAPI(BaseAPIView):
    serializer_class = CountryChoiceSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Common Apis"],
        query_serializer=ChoiceCommonGetSerializer,
        operation_description=f"return list of all Countrys",
        responses={
            200: serializer_class,
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    # @check_permission("master.view_country")
    def get(self, request, *args, **kwargs):
        # Phase 1 - retrive master choices and current tenant choices
        # Filter By Tenant Slug
        get_serializer = ChoiceCommonGetSerializer(data=self.request.GET)
        if not get_serializer.is_valid():
            return self.failure_response(
                errors=get_serializer.errors,
                message=ErrorMessage.VALIDATION_ERROR,
                status=status.HTTP_400_BAD_REQUEST,
            )
        master = get_serializer.validated_data.get("master")
        tenant_id = getattr(request, "tenant_id", None)

        query_filter = Q()
        # Apply search filter if search_fields is defined
        if tenant_id:
            query_filter |= Q(**{f"tenant__id": tenant_id})

        if master:
            query_filter |= Q(tenant__isnull=True)

        queryset = Country.objects.filter(query_filter)

        serializer = self.serializer_class(queryset, many=True)
        return self.success_response(
            data=serializer.data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )


class PlatformChoiceAPI(BaseAPIView):
    serializer_class = PlatformChoiceSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Common Apis"],
        query_serializer=ChoiceCommonGetSerializer,
        operation_description=f"return list of all Platforms",
        responses={
            200: serializer_class,
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    # @check_permission("master.view_platform")
    def get(self, request, *args, **kwargs):
        # Phase 1 - retrive master choices and current tenant choices
        get_serializer = ChoiceCommonGetSerializer(data=self.request.GET)
        if not get_serializer.is_valid():
            return self.failure_response(
                errors=get_serializer.errors,
                message=ErrorMessage.VALIDATION_ERROR,
                status=status.HTTP_400_BAD_REQUEST,
            )
        master = get_serializer.validated_data.get("master")
        tenant_id = getattr(request, "tenant_id", None)

        query_filter = Q()
        # Apply search filter if search_fields is defined
        if tenant_id:
            query_filter |= Q(**{f"tenant__id": tenant_id})

        if master:
            query_filter |= Q(tenant__isnull=True)

        queryset = Platform.objects.filter(query_filter)

        serializer = self.serializer_class(queryset, many=True)
        return self.success_response(
            data=serializer.data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )


class ProjectHeaderChoiceAPI(BaseAPIView):
    serializer_class = ProjectHeaderChoiceSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Common Apis"],
        operation_description=f"return list of all Project Headers",
        responses={
            200: serializer_class,
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    # @check_permission("testapp.view_project")
    def get(self, request, *args, **kwargs):
        project_id = kwargs.get("project_id", None)
        query_filter = Q()
        # Filter By Tenant Slug
        tenant_id = getattr(request, "tenant_id", None)
        if tenant_id:
            query_filter &= Q(**{f"project__tenant__id": tenant_id})

        if project_id:
            query_filter &= Q(**{f"project_id": project_id})
        queryset = ProjectHeader.objects.filter(query_filter).order_by("-id")

        serializer = self.serializer_class(queryset, many=True)
        return self.success_response(
            data=serializer.data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )


class DesignationChoiceAPI(BaseAPIView):
    serializer_class = DesignationChoiceSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Common Apis"],
        query_serializer=ChoiceCommonGetSerializer,
        operation_description=f"return list of all Designation",
        responses={
            200: serializer_class,
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    # @check_permission("master.view_designation")
    def get(self, request, *args, **kwargs):
        # Phase 1 - retrive master choices and current tenant choices
        # Filter By Tenant Slug
        get_serializer = ChoiceCommonGetSerializer(data=self.request.GET)
        if not get_serializer.is_valid():
            return self.failure_response(
                errors=get_serializer.errors,
                message=ErrorMessage.VALIDATION_ERROR,
                status=status.HTTP_400_BAD_REQUEST,
            )
        master = get_serializer.validated_data.get("master")
        tenant_id = getattr(request, "tenant_id", None)

        query_filter = Q()
        # Apply search filter if search_fields is defined
        if tenant_id:
            query_filter |= Q(**{f"tenant__id": tenant_id})

        if master:
            query_filter |= Q(tenant__isnull=True)

        queryset = Designation.objects.filter(query_filter)

        serializer = self.serializer_class(queryset, many=True)
        return self.success_response(
            data=serializer.data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )


class TenantGroupChoiceAPI(BaseAPIView):
    serializer_class = TenantGroupChoiceSerializer
    permission_classes = (IsAuthenticatedAndMFAEnabled,)

    @swagger_auto_schema(
        tags=["Common Apis"],
        operation_description=f"return list of all projects",
        responses={
            200: serializer_class,
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    @exception_handler()
    # @check_permission("testapp.view_project")
    def get(self, request, *args, **kwargs):
        query_filter = Q()
        # Filter By Tenant Slug
        tenant_id = getattr(request, "tenant_id", None)
        if tenant_id:
            query_filter &= Q(**{f"tenant__id": tenant_id})

        queryset = TenantGroup.objects.filter(query_filter).order_by("-id")

        serializer = self.serializer_class(queryset, many=True)
        return self.success_response(
            data=serializer.data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )



def get_latest_run(testcase,tags_dct):
    runs_per_feature = defaultdict(
            lambda: {
                "run_count": 0,
                "name": None,
                "tag": None,
                "failed": 0,
                "failed_count": 0,
                "passed_count": 0,
                "scenario_count": 0,
                # "duration": 0,
            }
        )
    run_data = testcase.result if testcase else {}
    if run_data is None:
        run_data = {}
    for feature in run_data.get("featureSummary", []):
        feature_name = feature.get("name")
        feature_slug = feature_name.replace(" API demo", "")
        tag = tags_dct.get(feature_slug)

        feature_info = runs_per_feature[feature_slug]
        feature_info["run_count"] += 1
        feature_info["name"] = feature_slug
        feature_info["tag"] = tag.title if tag else None
        feature_info["failed"] += feature.get("failed", False)
        feature_info["failed_count"] += feature.get("failedCount", 0)
        feature_info["passed_count"] += feature.get("passedCount", 0)
        feature_info["scenario_count"] += feature.get("scenarioCount", 0)
        # feature_info["duration"] += feature.get("durationMillis", 0)

    return runs_per_feature
class DashboardAPIView(BaseAPIView):
    @swagger_auto_schema(
        tags=["Common Apis"],
        operation_description=f"Returns dashboard data",
        responses={
            200: """{}""",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    @exception_handler()
    # @check_permission("testapp.view_project")
    def get(self, request, *args, **kwargs):
        tenant_id = getattr(request, "tenant_id", None)
        project_id = kwargs.get("project_id")
        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(
                errors={"project_id": ["Project does not exist."]},
                message=ErrorMessage.PROJECT_DOESNOT_EXIST,
                status=status.HTTP_404_NOT_FOUND,
            )
        testcase_count = TestCase.objects.filter(project_id=project_id).count()
        test_inputs_count = TestCaseInput.objects.filter(testcase__project_id=project_id).count()
        start_date=request.GET.get("start_date")
        end_date=request.GET.get("end_date")
        test_execution_qs = TestCaseExecution.objects.filter(
            project_id__tenant_id=tenant_id,
            project_id=project_id,
            env_id__project_id=project_id,
            testcase__isnull=True
            # on_demand=False
        )
        if start_date:
            test_execution_qs = test_execution_qs.filter(start_date__gte=start_date)

        if end_date:
            test_execution_qs = test_execution_qs.filter(end_date__lte=end_date)

        tags_qs = Tag.objects.filter(tenant_id=tenant_id)
        tags_dct = {tag.slug: tag for tag in tags_qs}

        total_runs = test_execution_qs.count()
        runs_per_env = (
            test_execution_qs.values("env_id", "env_id__title")
            .annotate(run_count=Count("id"))
            .order_by("-run_count")
        )

        # runs_per_tag = test_execution_qs.values('tags').annotate(run_count=Count('id')).order_by('-run_count')

        runs_per_month = (
            test_execution_qs.annotate(month=TruncMonth("start_date"))
            .values("month")
            .annotate(run_count=Count("id"))
            .order_by("month")
        )

        runs_per_feature = []
        total_features_failed = 0
        total_features_passed = 0
        total_failed_scenarios = 0
        total_passed_scenarios = 0

        runs_per_feature = defaultdict(
            lambda: {
                "run_count": 0,
                "name": None,
                "tag": None,
                "failed": 0,
                "failed_count": 0,
                "passed_count": 0,
                "scenario_count": 0,
                "duration": 0,
            }
        )

        for run in test_execution_qs:
            run_data = run.result
            if not run_data:
                run_data = {}

            features_failed = run_data.get("featuresFailed", 0)
            features_passed = run_data.get("featuresPassed", 0)
            total_features_failed += features_failed
            total_features_passed += features_passed
            total_failed_scenarios += run_data.get("scenariosfailed", 0)
            total_passed_scenarios += run_data.get("scenariosPassed", 0)

            for feature in run_data.get("featureSummary", []):
                feature_name = feature.get("name")
                feature_slug = feature_name.replace(" API demo", "")
                tag = tags_dct.get(feature_slug)

                feature_info = runs_per_feature[feature_slug]
                feature_info["run_count"] += 1
                feature_info["name"] = feature_slug
                feature_info["tag"] = tag.title if tag else None
                feature_info["failed"] += feature.get("failed", False)
                feature_info["failed_count"] += feature.get("failedCount", 0)
                feature_info["passed_count"] += feature.get("passedCount", 0)
                feature_info["scenario_count"] += feature.get("scenarioCount", 0)
                feature_info["duration"] += feature.get("durationMillis", 0)


        
        total_scenarios = total_passed_scenarios + total_failed_scenarios
        passed_percentage = (total_passed_scenarios / total_scenarios) * 100 if total_scenarios > 0 else 0
        failed_percentage = (total_failed_scenarios / total_scenarios) * 100 if total_scenarios > 0 else 0

        total_features = total_features_passed + total_features_failed
        passed_features_percentage = (total_features_passed / total_features) * 100 if total_features > 0 else 0
        failed_features_percentage = (total_features_failed / total_features) * 100 if total_features > 0 else 0
        
        latest_run = test_execution_qs.order_by('-id').first()
        latest_runs_per_feature = get_latest_run(latest_run,tags_dct)
        latest_run_data = run.result if latest_run else {}
        if latest_run_data is None:
            latest_run_data = {}
        data = {
            "total_runs": total_runs,
            "endpoint_count":testcase_count,
            "total_testcases":int(test_inputs_count) + int(testcase_count),
            "latest_passed":latest_run_data.get("scenariosPassed", 0),
            "latest_failed":latest_run_data.get("scenariosfailed", 0),
            "total_scenarios":total_scenarios,
            # "total_failed_scenarios": total_failed_scenarios,
            "total_passed_tests": total_passed_scenarios,
            "failed_scenario_percentage":failed_percentage,
            "passed_scenario_percentage":passed_percentage,
            "passed_features_percentage": passed_features_percentage,
            "failed_features_percentage": failed_features_percentage,
            "runs_per_env": runs_per_env,
            # "runs_per_tag": runs_per_tag,
            "runs_per_month": runs_per_month,
            "pass_fail_feature": latest_runs_per_feature,
            "runs_per_feature": runs_per_feature,
        }
        return self.success_response(
            data=data,
            message="Data retrieved successfully.",
            status=status.HTTP_200_OK,
        )
