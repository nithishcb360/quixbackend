from datetime import datetime, timedelta
import json
import time
from django.db import IntegrityError

from django.conf import settings
from rest_framework import serializers
from rest_framework.exceptions import NotFound
from slugify import slugify
import uuid
from django.utils import timezone
from standard.serializers import (
    DomainChoiceSerializer,
    PriorityChoiceSerializer,
    TagChoiceSerializer,
    TestCaseEnvChoiceSerializer,
    UserChoiceSerializer,
    PlatformChoiceSerializer
)
from master.models import Tenant
from standard.tasks import creat_updated_testcase_input_job, mvn_project_creation_job, run_automation_job, update_env_config_job
from testapp.models import (
    ExecutionTagReport,
    HeaderValues,
    OrgStatus,
    Project,
    ProjectEnvVar,
    ProjectHeader,
    ProjectMember,
    TestCase,
    TestCaseEnv,
    TestCaseExecution,
    TestCaseInput,
    TestEnvConfig,
    AIModule,
    AIModuleScenario,
    Domain,
)
from utils.core_api import update_inline_models
from utils.decorators import transactional_handler
from utils.env_manager import EnvironmentDetailsManager
from utils.karate_report import upload_reports_to_s3
from utils.karate_utils import creat_updated_testcase_input
from utils.maven_runner import MavenTestRunner
from utils.maven_utils import MavenProjectLocalManager, MavenProjectRemoteManager


class ProjectChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = (
            "id",
            "title",
            "slug",
            "proj_mngr",
        )



class ProjectListSerializer(serializers.ModelSerializer):
    proj_mngr=UserChoiceSerializer()
    test_mngr=UserChoiceSerializer()
    domain=DomainChoiceSerializer()
    platform_id=PlatformChoiceSerializer()
    created_by=UserChoiceSerializer()
    updated_by=UserChoiceSerializer()

    class Meta:
        model = Project
        fields = (
            "id",
            "title",
            # "slug",
            "description",
            "team_size",
            "testcase_count",
            # "tenant",
            "proj_mngr",
            "test_mngr",
            "domain",
            "platform_id",
            "start_date",
            "created_by",
            "updated_by",
        )

class ProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = (
            "id",
            "title",
            # "slug",
            "description",
            "team_size",
            "testcase_count",
            # "tenant",
            "proj_mngr",
            "test_mngr",
            "domain",
            "platform_id",
            "start_date",
            "created_by",
            "updated_by",
        )
        extra_kwargs = {"domain": {"required": True}}

    def validate(self, data):
        title = data.get("title")
        request = self.context.get("request")

        tenant_id = getattr(request, "tenant_id", None)

        # tenant=data.get("tenant")
        instance = self.instance
        if not instance:
            if Project.objects.filter(
                tenant_id=tenant_id, title__iexact=title
            ).exists():
                raise serializers.ValidationError(
                    {"title":"Project with this name already exists."}
                )
        else:
            if (
                Project.objects.filter(tenant_id=tenant_id, title__iexact=title)
                .exclude(id=instance.id)
                .exists()
            ):
                raise serializers.ValidationError(
                    {"title":"Project with this name already exists."}
                )

        return data

    @transactional_handler()
    def create(self, validated_data):
        request = self.context.get("request")
        tenant_id = getattr(request, "tenant_id", None)
        validated_data["created"] = datetime.now()
        # self.validate(validated_data)
        validated_data["tenant_id"] = tenant_id
        validated_data["created_by"] = request.user
        try:
            instance = super().create(validated_data)
        except IntegrityError:
            raise serializers.ValidationError({"title":"Project with this name already exists."})

        # if settings.CONNECT_TO_REMOTE:
        #     mvn_proj = MavenProjectRemoteManager()
        #     mvn_proj.generate_maven_project_on_remote(
        #         instance.tenant.name, instance.title
        #     )
        # else:
        #     mvn_proj = MavenProjectLocalManager()
        #     mvn_proj.generate_maven_project_on_local(
        #         instance.tenant.name, instance.title
        #     )
        print("Initializing project creation job")
        mvn_project_creation_job.delay(instance.tenant.name, instance.title, request.user.id)
        print("Completed project creation job")

        return instance

    @transactional_handler()
    def update(self, instance, validated_data):
        request = self.context.get("request")
        validated_data["updated"] = datetime.now()
        validated_data["title"] = instance.title
        validated_data["updated_by"] = request.user
        return super().update(instance, validated_data)
        # new_instance =  super().update(instance, validated_data)
        # if settings.CONNECT_TO_REMOTE:
        #     mvn_proj = MavenProjectLocalManager()
        #     mvn_proj.generate_maven_project_on_local(new_instance.tenant.name, new_instance.title)
        # else:
        #     mvn_proj = MavenProjectRemoteManager()
        #     mvn_proj.generate_maven_project_on_remote(new_instance.tenant.name, new_instance.title)

        # return new_instance


class ProjectUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = (
            "id",
            # "title",
            "description",
            # "slug",
            "team_size",
            "testcase_count",
            # "tenant",
            "proj_mngr",
            "test_mngr",
            "domain",
            "platform_id",
            "start_date",
            "created_by",
            "updated_by",
        )
        extra_kwargs = {
            "start_date": {"required": False},
        }

    @transactional_handler()
    def update(self, instance, validated_data):
        request = self.context.get("request")
        tenant_id = getattr(request, "tenant_id", None)
        validated_data["tenant_id"] = tenant_id
        validated_data["updated"] = datetime.now()
        validated_data["title"] = instance.title
        validated_data["updated_by"] = request.user
        return super().update(instance, validated_data)
        # new_instance =  super().update(instance, validated_data)
        # if settings.CONNECT_TO_REMOTE:
        #     mvn_proj = MavenProjectLocalManager()
        #     mvn_proj.generate_maven_project_on_local(new_instance.tenant.name, new_instance.title)
        # else:
        #     mvn_proj = MavenProjectRemoteManager()
        #     mvn_proj.generate_maven_project_on_remote(new_instance.tenant.name, new_instance.title)

        # return new_instance


class ProjectMemberListSerializer(serializers.ModelSerializer):
    member = UserChoiceSerializer()

    class Meta:
        model = ProjectMember
        fields = ["id", "project_id", "member", "start_date", "end_date"]


class ProjectMemberSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    can_delete = serializers.BooleanField(default=False)

    class Meta:
        model = ProjectMember
        fields = ["id", "member", "start_date", "end_date", "can_delete"]


class ProjectAssigneeSerializer(serializers.ModelSerializer):
    # project_id = serializers.PrimaryKeyRelatedField(
    #     queryset=Project.objects.all(), required=False
    # )
    members = ProjectMemberSerializer(many=True)

    class Meta:
        model = Project
        fields = [
            # "project_id",
            "members",
        ]

    @transactional_handler()
    def create(self, validated_data):
        kwargs = self.context.get("kwargs", {})
        project_id = kwargs.get("pk")
        instance = Project.objects.get(id=int(project_id))
        members = validated_data.get("members", [])
        for member in members:
            member_id = member.get("member")
            proj_member_id = member.get("id")
            if (
                proj_member_id
                and not ProjectMember.objects.filter(
                    project_id=instance, id=proj_member_id
                ).exists()
            ):
                raise serializers.ValidationError({"members": f"Invalid member id."})
            if (
                not proj_member_id
                and ProjectMember.objects.filter(
                    project_id=instance, member=member_id
                ).exists()
            ):
                raise serializers.ValidationError(
                    {
                        "members": f"Member with ID {member_id} already exists in the project."
                    }
                )

        args = {
            "main_model": Project,
            "child_model": ProjectMember,
            "fk_fld": "project_id",
            "instance": instance,
        }
        members = update_inline_models(members, args)
        return instance


class ProjectEnvVarSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectEnvVar
        fields = [
            "id",
            "key",
        ]
        extra_kwargs = {
            "key": {"required": True},
        }

    @transactional_handler()
    def create(self, validated_data):
        # request = self.context.get("request")
        # Check Project Id
        kwargs = self.context.get("kwargs", {})
        project_id = kwargs.get("project_id")
        key = validated_data.get("key")
        validated_data["project_id"] = project_id
        if ProjectEnvVar.objects.filter(project=project_id, key__iexact=key).exists():
            raise serializers.ValidationError(
                {"key": "Key with this name already exist."}
            )

        return super().create(validated_data)


class TestEnvConfigListSerializer(serializers.ModelSerializer):
    proj_var=ProjectEnvVarSerializer()
    class Meta:
        model = TestEnvConfig
        fields = ["id", "proj_var", "key_name", "key_value"]


class TestEnvConfigDetailSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    can_delete = serializers.BooleanField(default=False)

    class Meta:
        model = TestEnvConfig
        fields = ["id", "proj_var", "key_name", "key_value", "can_delete"]
        extra_kwargs = {
            "proj_var": {"required": False},
            "key_name": {"required": False},
            "Key_value": {"required": False},
        }


class ProjectHeaderListSerializer(serializers.ModelSerializer):
    # project = ProjectChoiceSerializer()
    class Meta:
        model = ProjectHeader
        fields = ["id", "key"]


class ProjectHeaderDetailSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.all(), required=True
    )

    class Meta:
        model = ProjectHeader
        fields = ["project", "key"]
        extra_kwargs = {"key": {"required": False}}

    @transactional_handler()
    def create(self, validated_data):
        return super().create(validated_data)

    @transactional_handler()
    def update(self, instance, validated_data):
        return super().update(instance, validated_data)


class HeaderValuesListSerializer(serializers.ModelSerializer):
    proj_header = ProjectHeaderListSerializer()

    class Meta:
        model = HeaderValues
        fields = ["id", "value", "proj_header"]


class HeaderValuesDetailSerializer(serializers.ModelSerializer):
    proj_header = serializers.PrimaryKeyRelatedField(
        queryset=ProjectHeader.objects.all(), required=True
    )
    id = serializers.IntegerField(required=False)
    can_delete = serializers.BooleanField(default=False)

    class Meta:
        model = HeaderValues
        fields = ["id", "value", "proj_header", "can_delete"]
        extra_kwargs = {
            "value": {"required": False},
        }


class TestCaseEnvListSerializer(serializers.ModelSerializer):
    test_env_configs = serializers.SerializerMethodField()
    header_values = serializers.SerializerMethodField()
    created_by = UserChoiceSerializer()
    updated_by = UserChoiceSerializer()
    project_id = ProjectChoiceSerializer()

    class Meta:
        model = TestCaseEnv
        fields = (
            "id",
            "title",
            "project_id",
            "base_url",
            "login_url",
            "payload",
            "token_key_name",
            "token_type",
            "auth_type",
            "created_by",
            "updated_by",
            "test_env_configs",
            "header_values",
        )

    def get_test_env_configs(self, obj):
        conf_objs = TestEnvConfig.objects.filter(test_env=obj)
        return TestEnvConfigListSerializer(conf_objs, many=True).data

    def get_header_values(self, obj):
        header_objs = HeaderValues.objects.filter(env=obj)
        return HeaderValuesListSerializer(header_objs, many=True).data


class TestCaseEnvDetailSerializer(serializers.ModelSerializer):
    test_env_configs = TestEnvConfigDetailSerializer(many=True, required=False)
    header_values = HeaderValuesDetailSerializer(many=True, required=False)

    class Meta:
        model = TestCaseEnv
        fields = (
            "id",
            "title",
            "base_url",
            "login_url",
            "token_key_name",
            "token_type",
            "auth_type",
            "payload",
            "test_env_configs",
            "header_values",
        )

        extra_kwargs = {
            "title": {"required": True},
            "base_url": {"required": True},
            "login_url": {"required": False},
            "token_key_name": {"required": False},
            "token_type": {"required": False},
            "auth_type": {"required": False},
            "test_env_configs": {"required": False},
            "header_values": {"required": False},
        }

    def validate_payload(self,value):
        if value:
            try:
                if isinstance(value, str):
                    value = json.loads(value)
                elif isinstance(value, dict):
                    pass
                elif isinstance(value, list):
                    raise serializers.ValidationError("The JSON should contain only one object.")
                else:
                    raise serializers.ValidationError("The payload must be a valid JSON object.")
            except (json.JSONDecodeError, TypeError) as e:
                raise serializers.ValidationError("Invalid JSON format in payload field.")
        
        return value
    
    def validate_title(self, value):
        kwargs = self.context.get("kwargs", {})
        project_id = kwargs.get("project_id")

        instance = self.instance
        if not instance:
            if TestCaseEnv.objects.filter(
                project_id_id=project_id, title__iexact=value
            ).exists():
                raise serializers.ValidationError(
                    "Environment with this name already exists."
                )
        else:
            if (
                TestCaseEnv.objects.filter(
                    project_id_id=project_id, title__iexact=value
                )
                .exclude(id=instance.id)
                .exists()
            ):
                raise serializers.ValidationError(
                    "Environment with this name already exists."
                )

        return value

    def validate_base_url(self, value):
        if not value:
            raise serializers.ValidationError("base_url is required.")
        return value

    @transactional_handler()
    def create(self, validated_data):
        request = self.context.get("request")

        # Check Project Id
        kwargs = self.context.get("kwargs", {})
        project_id = kwargs.get("project_id")

        test_env_configs = validated_data.pop("test_env_configs", [])
        header_values = validated_data.pop("header_values", [])
        # Map Created User to Test Env
        validated_data["created_by"] = request.user
        # Map Project To Test Env
        validated_data["project_id_id"] = project_id
        instance = super().create(validated_data)

        test_env_config_args = {
            "main_model": TestCaseEnv,
            "child_model": TestEnvConfig,
            "fk_fld": "test_env",
            "instance": instance,
        }
        instance = update_inline_models(test_env_configs, test_env_config_args)

        header_values_args = {
            "main_model": TestCaseEnv,
            "child_model": HeaderValues,
            "fk_fld": "env",
            "instance": instance,
        }
        instance = update_inline_models(header_values, header_values_args)
        # test_env_file = EnvironmentDetailsManager(instance.project_id, instance)
        # test_env_file.save_env_details()
        update_env_config_job.delay(instance.id, request.user.id, is_create=True)
        return instance

    @transactional_handler()
    def update(self, instance, validated_data):
        request = self.context.get("request")

        # Check Project Id
        kwargs = self.context.get("kwargs", {})
        test_env_configs = validated_data.pop("test_env_configs", [])
        header_values = validated_data.pop("header_values", [])
        instance = super().update(instance, validated_data)
        instance.updated_by = request.user

        test_env_config_args = {
            "main_model": TestCaseEnv,
            "child_model": TestEnvConfig,
            "fk_fld": "test_env",
            "instance": instance,
        }
        instance = update_inline_models(test_env_configs, test_env_config_args)

        header_values_args = {
            "main_model": TestCaseEnv,
            "child_model": HeaderValues,
            "fk_fld": "env",
            "instance": instance,
        }
        instance = update_inline_models(header_values, header_values_args)

        instance.save()
        # test_env_file = EnvironmentDetailsManager(instance.project_id, instance)
        # test_env_file.save_env_details()
        update_env_config_job.delay(instance.id, request.user.id, is_create=True)
        return instance


class TestCaseInputListSerializer(serializers.ModelSerializer):
    class Meta:
        model = TestCaseInput
        fields = [
            "id",
            "title",
            "description",
            "summary",
            "test_status",
            "req_body",
            "additional_param",
        ]


class TestCaseInputDetailSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    can_delete = serializers.BooleanField(default=False)

    class Meta:
        model = TestCaseInput
        fields = [
            "id",
            "can_delete",
            "title",
            "description",
            "summary",
            "test_status",
            # "req_body",
            "additional_param",
        ]


class OrgStatusListSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrgStatus
        fields = ["id", "title"]


class TestCaseListSerializer(serializers.ModelSerializer):
    test_case_inputs = serializers.SerializerMethodField()
    created_by = UserChoiceSerializer()
    updated_by = UserChoiceSerializer()
    test_status = OrgStatusListSerializer()
    priority_id = PriorityChoiceSerializer()
    testcase_environment_id = TestCaseEnvChoiceSerializer()
    domain = DomainChoiceSerializer()
    tag = TagChoiceSerializer()

    class Meta:
        model = TestCase
        fields = (
            "id",
            "testid",
            "testcasename",
            "description",
            "slug",
            "test_status",
            "priority_id",
            "testcase_environment_id",
            "domain",
            "req_body",
            "additional_param",
            "tag",
            "method",
            "tool_type",
            "source",
            "order_no",
            # "module_scenario"
            "comment",
            "test_case_inputs",
            "created_by",
            "updated_by",
        )

    def get_test_case_inputs(self, obj):
        conf_objs = TestCaseInput.objects.filter(testcase=obj)
        return TestCaseInputListSerializer(conf_objs, many=True).data


class TestCaseDetailSerializer(serializers.ModelSerializer):
    test_case_inputs = TestCaseInputDetailSerializer(many=True, required=False)

    class Meta:
        model = TestCase
        fields = (
            "id",
            "testcasename",
            "description",
            "test_status",
            "priority_id",
            "testcase_environment_id",
            "domain",
            # "req_body",
            "additional_param",
            "tag",
            "method",
            "tool_type",
            "source",
            "order_no",
            "module_scenario",
            "comment",
            "test_case_inputs",
        )

        extra_kwargs = {
            "testcasename": {"required": True},
            "description": {"required": False},
            "test_status": {"required": False},
            "priority_id": {"required": False},
            "testcase_environment_id": {"required": False},
            "domain": {"required": False},
            # "req_body": {"required": False},
            "additional_param": {"required": False},
            "tag": {"required": False},
            "tool_type": {"required": False},
            "source": {"required": False},
            "order_no": {"required": False},
            "comment": {"required": False},
            "module_scenario": {"required": False},
        }

    # make required false for update
    def get_fields(self):
        fields = super().get_fields()
        if self.instance is not None:
            optional_fields = ['testcasename']  # Add fields you want to make optional here
            for field_name in optional_fields:
                if field_name in fields:
                    fields[field_name].required = False
        return fields

    @transactional_handler()
    def create(self, validated_data):
        request = self.context.get("request")

        # Check Project Id
        kwargs = self.context.get("kwargs", {})
        project_id = kwargs.get("project_id")

        test_case_inputs = validated_data.pop("test_case_inputs", [])
        # Map Created User to Test Env
        validated_data["created_by"] = request.user
        # Map Project To Test Env
        validated_data["project_id"] = project_id
        validated_data["source"] = "api"
        add_params = validated_data.get("additional_param",{})
        validated_data["req_body"] = add_params.get("request",{})
        validated_data["testid"] = uuid.uuid4().hex
        instance = super().create(validated_data)

        for test_case_input in test_case_inputs:
            if 'request' in test_case_input['additional_param']:
                test_case_input['req_body'] = test_case_input['additional_param']['request']

        test_case_input_args = {
            "main_model": TestCase,
            "child_model": TestCaseInput,
            "fk_fld": "testcase",
            "instance": instance,
        }
        instance = update_inline_models(test_case_inputs, test_case_input_args)
        # parent_tag = None
        # if instance.tag:
        #     parent_tag = instance.tag.parent.slug if instance.tag.parent else None
        # tag = instance.tag.slug if instance.tag else "General"
        # creat_updated_testcase_input(instance.project, instance, tag, parent_tag)
        creat_updated_testcase_input_job.delay(instance.id, request.user.id)
        return instance

    @transactional_handler()
    def update(self, instance, validated_data):
        request = self.context.get("request")

        # Check Project Id
        kwargs = self.context.get("kwargs", {})
        test_case_inputs = validated_data.pop("test_case_inputs", [])
        add_params = validated_data.get("additional_param",{})
        validated_data["req_body"] = add_params.get("request",{})
        instance = super().update(instance, validated_data)
        instance.updated_by = request.user
        for test_case_input in test_case_inputs:
            if 'request' in test_case_input['additional_param']:
                test_case_input['req_body'] = test_case_input['additional_param']['request']


        test_case_input_args = {
            "main_model": TestCase,
            "child_model": TestCaseInput,
            "fk_fld": "testcase",
            "instance": instance,
        }
        instance = update_inline_models(test_case_inputs, test_case_input_args)
        instance.save()
        # parent_tag=instance.tag.parent.slug if instance.tag.parent else None
        # parent_tag = None
        # if instance.tag:
        #     parent_tag = instance.tag.parent.slug if instance.tag.parent else None
        # tag = instance.tag.slug if instance.tag else "General"
        # creat_updated_testcase_input(instance.project, instance, tag, parent_tag)
        creat_updated_testcase_input_job.delay(instance.id, request.user.id)

        return instance

class ExecutionTagReportSerializer(serializers.ModelSerializer):
    tag = TagChoiceSerializer()

    class Meta:
        model = ExecutionTagReport
        fields = ("id","tag","test_count","report_url","result")

class TestExecutionListSerializer(serializers.ModelSerializer):
    env_id = TestCaseEnvChoiceSerializer()
    tags = TagChoiceSerializer(many=True)
    project = ProjectChoiceSerializer()
    module_reports = ExecutionTagReportSerializer(many=True)

    class Meta:
        model = TestCaseExecution
        fields = (
            "id",
            "testrun_id",
            "tags",
            "project",
            "env_id",
            "method",
            "start_date",
            "end_date",
            "status",
            "report_url",
            "total_test_count",
            "total_failed",
            "module_reports"
        )

METHOD_CHOICES = [
    ("get", "Get"),
    ("post", "Post"),
    ("put", "Put"),
    ("patch", "Patch"),
]


class TestExecutionSerializer(serializers.ModelSerializer):
    # method = serializers.ChoiceField(
    #     choices=METHOD_CHOICES, required=False, allow_null=True
    # )
    # test_id = serializers.CharField(max_length=50,required=False, allow_null=True)
    test_id = serializers.PrimaryKeyRelatedField(
        queryset=TestCase.objects.all(), required=False,allow_null=True
    )
    methods = serializers.MultipleChoiceField(
        choices=METHOD_CHOICES, required=False, allow_null=True
    )
    is_auth_req = serializers.BooleanField(default=False)
    ondemand = serializers.BooleanField(default=False)

    class Meta:
        model = TestCaseExecution
        fields = (
            "id",
            "tags",
            "methods",
            "test_id",
            "env_id",
            "is_auth_req",
            "start_date",
            "end_date",
            "status",
            "report_url",
            "ondemand"
        )
        extra_kwargs = {
            "tags": {"required": False,"allow_null":True},
            "env_id": {"required": True,},
            "start_date": {"read_only": True},
            "end_date": {"read_only": True},
            "status": {"read_only": True},
            "report_url": {"read_only": True},
        }

    def validate_env_id(self,value):
        if not value:
            raise serializers.ValidationError("This field is required.")
        return value
    
    @transactional_handler()
    def create(self, validated_data):
        request = self.context.get("request")

        # Check Project Id
        kwargs = self.context.get("kwargs", {})
        project_id = kwargs.get("project_id")
        env_id = validated_data.get("env_id")
        try:
            TestCaseEnv.objects.get(id=env_id.id, project_id=project_id)
        except TestCaseEnv.DoesNotExist:
            raise serializers.ValidationError({"env_id":["Invalid environment id"]})
        except Exception as e:
            raise e
        
        testcase_pre = validated_data.get("test_id")
        stuck_cutoff = timezone.now() - timedelta(hours=1)
        inprogress_qs = TestCaseExecution.objects.filter(
            env_id=env_id,
            testcase=testcase_pre,
            status="In Progress",
            start_date__gte=stuck_cutoff,
        )
        if inprogress_qs.exists():
            raise serializers.ValidationError({
                "non_field_errors": [
                    "A test execution is already in progress for this test case and environment. "
                    "Please wait for it to finish before starting a new run."
                ]
            })

        validated_data["created_by"] = request.user
        validated_data["testrun_id"] = uuid.uuid4().hex
        is_auth_req = validated_data.pop("is_auth_req",False)
        on_demand = validated_data.pop("ondemand",False)
        validated_data["on_demand"] = on_demand
        tags = validated_data.get("tags", [])
        # method = validated_data.get("method")
        methods = validated_data.pop("methods",[])
        validated_data["method"]=','.join(methods) if methods else None
        mvn_tags = [tag.slug for tag in tags]
        # if method:
        #     mvn_tags.append(method)
        if methods:
            mvn_tags.extend(methods)
            # mvn_tags.extend([methd.lower() for methd in methods])
        testcase = validated_data.pop("test_id",None)
        # print(test_id_tag,'test_id_tag')
        validated_data["testcase"] = testcase
        test_id_tag = testcase.id if testcase else None

        if test_id_tag:
            mvn_tags.append(test_id_tag)
        # print(mvn_tags, "mvn_tags")
        validated_data["start_date"] = datetime.now()
        validated_data["project"] = env_id.project_id
        validated_data["status"] = "In Progress"
        instance = super().create(validated_data)
        # maven_runner = MavenTestRunner(
        #     instance.env_id.project_id, env_id, mvn_tags, is_auth_req
        # )
        # report_exist, report_path = maven_runner.run_automation()
        # # print(report_exist, report_path, "asasasasa")
        # report_url = None
        # report_url = upload_reports_to_s3(
        #     instance.testrun_id,
        #     instance.env_id.project_id.tenant,
        #     instance.env_id.project_id,
        #     instance.env_id,
        # )
        # instance.end_date = datetime.now()
        # instance.report_url = report_url
        # instance.save()
        run_automation_job.delay(instance.id, mvn_tags, is_auth_req, request.user.id, test_id_tag)
        # maven_runner = MavenTestRunner(
        #     instance.env_id.project_id, instance.env_id, mvn_tags, is_auth_req
        # )
        # maven_runner.run_automation()
        return instance


class TestCaseChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = TestCase
        fields = [
            "id",
            "testid",
            "testcasename",
            "description",
        ]


class AIModuleChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIModule
        fields = [
            "id",
            "title",
            "description",
            "description",
        ]


class AIModuleScenarioListSerializer(serializers.ModelSerializer):
    approved_by = UserChoiceSerializer()
    created_by = UserChoiceSerializer()
    updated_by = UserChoiceSerializer()
    module = AIModuleChoiceSerializer()
    test_cases = serializers.SerializerMethodField()

    class Meta:
        model = AIModuleScenario
        fields = [
            "id",
            "prompt",
            "response",
            "module",
            "is_approved",
            "approved_at",
            "approved_by",
            "created_by",
            "updated_by",
            "test_cases",
        ]

    def get_test_cases(self, obj):
        test_case_objs = TestCase.objects.filter(module_scenario=obj)
        return TestCaseChoiceSerializer(test_case_objs, many=True).data


class AIModuleScenarioDetailSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    can_delete = serializers.BooleanField(default=False)

    class Meta:
        model = AIModuleScenario
        fields = [
            "id",
            "can_delete",
            "prompt",
            "response",
        ]

        extra_kwargs = {
            "prompt": {"required": True},
            "response": {"required": True},
        }

    def validate(self, data):
        # Only Admin Can Approve
        request = self.context.get("request")
        if self.instance:
            data["updated_by"] = request.user
        else:
            data["created_by"] = request.user

        return data


class AIModuleListSerializer(serializers.ModelSerializer):
    scenarios = AIModuleScenarioListSerializer(many=True)
    domain = DomainChoiceSerializer()
    approved_by = UserChoiceSerializer()

    class Meta:
        model = AIModule
        fields = [
            "id",
            "title",
            "description",
            "is_approved",
            "domain",
            "approved_by",
            "approved_at",
            "scenarios",
        ]


class AIModuleGetSerializer(serializers.ModelSerializer):
    domain = DomainChoiceSerializer()
    approved_by = UserChoiceSerializer()

    class Meta:
        model = AIModule
        fields = [
            "id",
            "title",
            "description",
            "is_approved",
            "domain",
            "approved_by",
            "approved_at",
        ]


class AIModuleDetailSerializer(serializers.ModelSerializer):
    scenarios = AIModuleScenarioDetailSerializer(many=True, required=False)
    domain = serializers.PrimaryKeyRelatedField(
        queryset=Domain.objects.all(), required=False
    )

    class Meta:
        model = AIModule
        fields = [
            "title",
            "description",
            "domain",
            "scenarios",
        ]

        extra_kwargs = {
            "title": {"required": True},
            "description": {"required": False},
        }

    # make required false for update
    def get_fields(self):
        fields = super().get_fields()
        if self.instance is not None:
            optional_fields = ['title']  
            for field_name in optional_fields:
                if field_name in fields:
                    fields[field_name].required = False
        return fields


    @transactional_handler()
    def create(self, validated_data):
        request = self.context.get("request")
        scenarios = validated_data.pop("scenarios", [])
        tenant_id = getattr(request, "tenant_id", None)
        if tenant_id:
            validated_data["tenant_id"] = tenant_id
        try:
            instance = super().create(validated_data)
        except IntegrityError:
            raise serializers.ValidationError({"title": "Title already exists."})

        scenarios_args = {
            "main_model": AIModule,
            "child_model": AIModuleScenario,
            "fk_fld": "module",
            "instance": instance,
        }
        instance = update_inline_models(scenarios, scenarios_args)

        return instance

    @transactional_handler()
    def update(self, instance, validated_data):
        scenarios = validated_data.pop("scenarios", [])
        try:
            instance = super().update(instance, validated_data)
        except IntegrityError:
            raise serializers.ValidationError({"title": "Title already exists."})

        scenarios_args = {
            "main_model": AIModule,
            "child_model": AIModuleScenario,
            "fk_fld": "module",
            "instance": instance,
        }
        instance = update_inline_models(scenarios, scenarios_args)
        instance.save()

        return instance

class PostmanSerializer(serializers.Serializer):
    collection_file = serializers.FileField(required=True)
    env_file = serializers.FileField(required=False)
    
class SwaggerSerializer(serializers.Serializer):
    swagger_url = serializers.URLField(required=True)

class CSVSerializer(serializers.Serializer):
    file = serializers.FileField(required=True)


class GroupedTestCaseSerializer(serializers.ModelSerializer):
    path = serializers.SerializerMethodField()

    class Meta:
        model = TestCase
        fields = ['id', "testcasename",'method', 'path']

    def get_path(self, obj):
        return obj.additional_param.get('path', '')




class NewTestCaseDtlSerializer(serializers.ModelSerializer):
    path = serializers.SerializerMethodField()
    params = serializers.SerializerMethodField()
    tag = TagChoiceSerializer()

    class Meta:
        model = TestCase
        fields = ['id', "testcasename",'method',"tag", 'path',"req_body","params"]
    
    def get_path(self, obj):
        return obj.additional_param.get('path', '')

    def get_params(self, obj):
        return obj.additional_param.get('params', '')


class TestCasePostSerializer(serializers.ModelSerializer):
    path = serializers.CharField(max_length=255)
    params = serializers.JSONField(required=False)

    class Meta:
        model = TestCase
        fields = ['id', 'method',"tag", 'path',"req_body","params"]
        extra_kwargs = {"path": {"required": True},"tag":{"required":True},"params":{"required":False}}
    

    @transactional_handler()
    def create(self, validated_data):
        request = self.context.get("request")

        # Check Project Id
        kwargs = self.context.get("kwargs", {})
        project_id = kwargs.get("project_id")

        # Map Created User to Test Env
        new_data = {}
        new_data["created_by"] = request.user
        # Map Project To Test Env
        new_data["project_id"] = project_id
        new_data["source"] = "api"
        add_params = {
            "path":validated_data.get("path",""),
            "request":validated_data.get("req_body",{}),
            "params":validated_data.get("params",{}),
            "status_code":200
        }
        new_data["additional_param"] =add_params
        new_data["method"] = validated_data.get("method","Get")
        new_data["testcasename"] = validated_data.get("testcasename","default")
        new_data["tag"] = validated_data.get("tag")
        new_data["req_body"] = validated_data.get("req_body",{})
        new_data["testid"] = uuid.uuid4().hex
        # instance = super().create(validated_data)
        instance= TestCase.objects.create(**new_data)
        # parent_tag = None
        # if instance.tag:
        #     parent_tag = instance.tag.parent.slug if instance.tag.parent else None
        # tag = instance.tag.slug if instance.tag else "General"
        # creat_updated_testcase_input(instance.project, instance, tag, parent_tag)
        creat_updated_testcase_input_job.delay(instance.id, request.user.id)
        return instance

    # @transactional_handler()
    # def update(self, instance, validated_data):
    #     request = self.context.get("request")

    #     # Check Project Id
    #     kwargs = self.context.get("kwargs", {})
    #     test_case_inputs = validated_data.pop("test_case_inputs", [])
    #     add_params = validated_data.get("additional_param",{})
    #     validated_data["req_body"] = add_params.get("request",{})
    #     instance = super().update(instance, validated_data)
    #     instance.updated_by = request.user
    #     instance.save()
    #     # parent_tag=instance.tag.parent.slug if instance.tag.parent else None
    #     # parent_tag = None
    #     # if instance.tag:
    #     #     parent_tag = instance.tag.parent.slug if instance.tag.parent else None
    #     # tag = instance.tag.slug if instance.tag else "General"
    #     # creat_updated_testcase_input(instance.project, instance, tag, parent_tag)
    #     creat_updated_testcase_input_job.delay(instance.id, request.user.id)

    #     return instance



class NewTestCaseChoiceSerializer(serializers.ModelSerializer):
    path = serializers.SerializerMethodField()

    class Meta:
        model = TestCase
        fields = ['id', "testcasename",'method','path']
    
    def get_path(self, obj):
        return obj.additional_param.get('path', '')


class NewTestInputDtlSerializer(serializers.ModelSerializer):
    headers = serializers.SerializerMethodField()
    params = serializers.SerializerMethodField()
    testcase = NewTestCaseChoiceSerializer()

    class Meta:
        model = TestCaseInput
        fields = ['id', 'title',"testcase", "test_type", 'test_status',"req_body","params","headers","result"]
    
    def get_headers(self, obj):
        return obj.additional_param.get('header', '')

    def get_params(self, obj):
        return obj.additional_param.get('params', '')


class NewTestInputPostSerializer(serializers.ModelSerializer):
    # status_code = serializers.CharField(max_length=255)
    headers = serializers.JSONField(required=False)
    params = serializers.JSONField(required=False)

    class Meta:
        model = TestCaseInput
        fields = ['id', 'title','testcase', 'test_status',"req_body","params","headers"]
        extra_kwargs = {"title": {"required": True},"testcase":{"required":False},"params":{"required":False},"headers":{"required":False}}
    

    @transactional_handler()
    def create(self, validated_data):
        request = self.context.get("request")

        # Check Project Id
        kwargs = self.context.get("kwargs", {})
        project_id = kwargs.get("project_id")
        test_id = kwargs.get("test_id")

        # Map Created User to Test Env
        new_data = {}
        # Map Project To Test Env
        testcase = TestCase.objects.get(id=test_id)
        new_data["testcase"] = testcase
        add_params = {
            "path":testcase.additional_param.get("path",""),
            "request":validated_data.get("req_body",{}),
            "params":validated_data.get("params",{}),
            "header":validated_data.get("headers",{}),
            "status_code":validated_data.get("test_status",200)
        }
        new_data["additional_param"] =add_params
        new_data["test_status"] = validated_data.get("test_status",200)
        new_data["title"] = validated_data.get("title")
        new_data["req_body"] = validated_data.get("req_body",{})
        instance= TestCaseInput.objects.create(**new_data)

        # parent_tag = None
        # if testcase.tag:
        #     parent_tag = testcase.tag.parent.slug if testcase.tag.parent else None
        # tag = testcase.tag.slug if testcase.tag else "General"
        # creat_updated_testcase_input(testcase.project, testcase, tag, parent_tag)
        creat_updated_testcase_input_job.delay(testcase.id, request.user.id)
        return instance
    
    # @transactional_handler()
    # def update(self, instance, validated_data):
    #     request = self.context.get("request")

    #     # Check Project Id
    #     kwargs = self.context.get("kwargs", {})
    #     project_id = kwargs.get("project_id")
    #     test_id = kwargs.get("test_id")

    #     # Map Created User to Test Env
    #     new_data = {}
    #     # Map Project To Test Env
    #     testcase = TestCase.objects.get(id=test_id)
    #     new_data["testcase"] = testcase
    #     add_params = {
    #         "path":testcase.additional_param.get("path",""),
    #         "request":validated_data.get("req_body",{}),
    #         "params":validated_data.get("params",{}),
    #         "header":validated_data.get("headers",{}),
    #         "status_code":validated_data.get("test_status",200)
    #     }
    #     new_data["additional_param"] =add_params
    #     new_data["test_status"] = validated_data.get("test_status",instance.test_status)
    #     new_data["title"] = validated_data.get("title",instance.title)
    #     new_data["req_body"] = validated_data.get("req_body",{})
    #     new_instance= TestCaseInput.objects.filter(id=instance.id).update(**new_data)

    #     # parent_tag = None
    #     # if testcase.tag:
    #     #     parent_tag = testcase.tag.parent.slug if testcase.tag.parent else None
    #     # tag = testcase.tag.slug if testcase.tag else "General"
    #     # creat_updated_testcase_input(testcase.project, testcase, tag, parent_tag)
    #     creat_updated_testcase_input_job.delay(testcase.id, request.user.id)
    #     instance.refresh_from_db()
    #     return instance





class NewTestInputPutSerializer(serializers.ModelSerializer):
    # status_code = serializers.CharField(max_length=255)
    headers = serializers.JSONField(required=False,allow_null=True)
    params = serializers.JSONField(required=False,allow_null=True)

    class Meta:
        model = TestCaseInput
        fields = ['id', 'title','testcase', 'test_status',"req_body","params","headers"]
        extra_kwargs = {"title": {"required": False},"testcase":{"required":False},"params":{"required":False},"req_body":{"required":False},"headers":{"required":False}}
    

    @transactional_handler()
    def update(self, instance, validated_data):
        request = self.context.get("request")

        # Check Project Id
        kwargs = self.context.get("kwargs", {})
        project_id = kwargs.get("project_id")
        test_id = kwargs.get("test_id")

        # Map Created User to Test Env
        new_data = {}
        # Map Project To Test Env
        testcase = TestCase.objects.get(id=test_id)
        new_data["testcase"] = testcase
        print(instance.additional_param,'-----')
        add_params = {
            "path":testcase.additional_param.get("path",instance.additional_param.get("path",'')),
            "request":validated_data.get("req_body",instance.additional_param.get("request",{})),
            "params":validated_data.get("params",instance.additional_param.get("params",{})),
            "header":validated_data.get("headers",instance.additional_param.get("header",{})),
            "status_code":validated_data.get("test_status",instance.additional_param.get("status_code",200))
        }
        new_data["additional_param"] =add_params
        new_data["test_status"] = validated_data.get("test_status",instance.test_status)
        new_data["title"] = validated_data.get("title",instance.title)
        new_data["req_body"] = validated_data.get("req_body",instance.req_body)
        new_instance= TestCaseInput.objects.filter(id=instance.id).update(**new_data)

        # parent_tag = None
        # if testcase.tag:
        #     parent_tag = testcase.tag.parent.slug if testcase.tag.parent else None
        # tag = testcase.tag.slug if testcase.tag else "General"
        # creat_updated_testcase_input(testcase.project, testcase, tag, parent_tag)
        creat_updated_testcase_input_job.delay(testcase.id, request.user.id)
        instance.refresh_from_db()
        return instance