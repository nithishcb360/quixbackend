from django.db import models
from accounts.models import User
from django_extensions.db.models import (
    TitleSlugDescriptionModel,
    TimeStampedModel,
    TitleDescriptionModel,
)
from django.utils.text import slugify
import uuid
from master.models import (
    Designation,
    Domain,
    JiraConfig,
    Tag,
    OrgStatus,
    Platform,
    Priority,
    Tenant,
)

# Create your models here.


class AIModule(TitleSlugDescriptionModel, TimeStampedModel):
    id = models.BigAutoField(primary_key=True, editable=False, db_column="module_id")
    tenant = models.ForeignKey(Tenant, related_name="modules", on_delete=models.CASCADE)
    is_approved = models.BooleanField(default=False)
    domain = models.ForeignKey(
        Domain,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="domain",
    )
    approved_by = models.ForeignKey(
        User,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="approved_by",
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "AIModule"
        verbose_name_plural = "AIModules"
        db_table = "AIModule"

        constraints = [
            models.UniqueConstraint(
                fields=["title", "tenant"], name="title_tenant_unique"
            ),
        ]

    def __str__(self):
        return f"{self.title}"


class AIModuleScenario(TimeStampedModel):
    id = models.BigAutoField(
        primary_key=True, editable=False, db_column="module_scenario_id"
    )
    module = models.ForeignKey(
        AIModule, related_name="scenarios", on_delete=models.CASCADE
    )
    prompt = models.TextField()
    response = models.JSONField(null=True, blank=True)
    is_approved = models.BooleanField(default=False)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        User,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="approved_by",
    )
    created_by = models.ForeignKey(
        User,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="created_by",
    )
    updated_by = models.ForeignKey(
        User,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="updated_by",
    )

    class Meta:
        verbose_name = "AIModuleScenario"
        verbose_name_plural = "AIModuleScenarios"
        db_table = "AIModuleScenario"

    def __str__(self):
        return f"{self.module.title}"


class Teammember(TimeStampedModel):
    id = models.BigAutoField(
        primary_key=True, editable=False, db_column="teammember_id"
    )
    name = models.CharField(max_length=255, null=True, blank=True)
    designation_id = models.ForeignKey(
        Designation,
        related_name="+",
        on_delete=models.CASCADE,
        db_column="designation_id",
    )
    user = models.ForeignKey(
        User, related_name="+", on_delete=models.CASCADE, db_column="user"
    )
    email = models.EmailField(null=True, blank=True)
    tenant = models.ForeignKey(
        Tenant, related_name="+", on_delete=models.CASCADE, db_column="tenant_id"
    )
    created_by = models.ForeignKey(
        User,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="created_by",
    )
    updated_by = models.ForeignKey(
        User,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="updated_by",
    )

    class Meta:
        unique_together = ("email", "tenant")
        verbose_name = "Teammember"
        verbose_name_plural = "Teammembers"
        db_table = "teammember"

    def __str__(self):
        return f"{self.name}-{self.designation_id.title}"


class Project(TitleSlugDescriptionModel, TimeStampedModel):
    id = models.BigAutoField(primary_key=True, editable=False, db_column="project_id")
    team_size = models.IntegerField(default=0)
    testcase_count = models.IntegerField(default=0, null=True, blank=True)
    tenant = models.ForeignKey(
        Tenant,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="tenant_id",
    )
    # proj_manager = models.ForeignKey(
    #     Teammember,
    #     related_name="+",
    #     on_delete=models.CASCADE,
    #     null=True,
    #     blank=True,
    #     db_column="team_member_projmanager_id",
    # )
    # test_manger = models.ForeignKey(
    #     Teammember,
    #     related_name="+",
    #     on_delete=models.CASCADE,
    #     null=True,
    #     blank=True,
    #     db_column="team_member_testmanger_id",
    # )
    proj_mngr = models.ForeignKey(
        User,
        related_name="+",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        db_column="team_member_projmanager_id",
    )
    test_mngr = models.ForeignKey(
        User,
        related_name="+",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        db_column="team_member_testmanger_id",
    )
    domain = models.ForeignKey(
        Domain,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="domain",
    )
    # web_url = models.CharField(max_length=255, null=True, blank=True)
    # context_path = models.CharField(max_length=255, null=True, blank=True)
    # api_path = models.CharField(max_length=255, null=True, blank=True)
    platform_id = models.ForeignKey(
        Platform,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="platform_id",
    )
    start_date = models.DateTimeField(null=False, blank=False)
    created_by = models.ForeignKey(
        User,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="created_by",
    )
    updated_by = models.ForeignKey(
        User,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="updated_by",
    )

    class Meta:
        verbose_name = "Project"
        verbose_name_plural = "Projects"
        db_table = "project"
        unique_together = ('title', 'tenant')

        permissions = [
            ("assign_member", "Can assign members"),
        ]


    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title}"


class ProjectMember(TimeStampedModel):
    id = models.BigAutoField(
        primary_key=True, editable=False, db_column="project_member_id"
    )
    project_id = models.ForeignKey(
        Project, related_name="project_members", on_delete=models.CASCADE, db_column="project_id"
    )
    # team_member_id = models.ForeignKey(
    #     Teammember,
    #     related_name="+",
    #     on_delete=models.CASCADE,
    #     db_column="team_member_id",
    # )
    member = models.ForeignKey(
        User,
        related_name="+",
        on_delete=models.CASCADE,
        db_column="member_id",
        null=True
    )
    start_date = models.DateTimeField(blank=False,null=False)
    end_date = models.DateTimeField(blank=True, null=True)

    class Meta:
        verbose_name = "ProjectMember"
        verbose_name_plural = "ProjectMember"
        db_table = "project_member"

        # permissions = [
        #     ("assign_member", "Can assign members to a project"),
        # ]


class TestCaseEnv(TitleSlugDescriptionModel, TimeStampedModel):
    AUTH_TYPES = [("no_auth","No Auth"),
                  ("basic_auth","Basic Auth"),
                  ("bearer_token","Bearer Token"),]
    id = models.BigAutoField(
        primary_key=True, editable=False, db_column="testcase_env_id"
    )
    project_id = models.ForeignKey(
        Project,
        related_name="+",
        blank=True,
        null=True,
        on_delete=models.CASCADE,
        db_column="project_id",
    )
    base_url = models.URLField(max_length=255, blank=True, null=True)
    login_url = models.URLField(max_length=255, null=True,blank=True,)
    payload = models.JSONField(
        null=True,
        blank=True,
    )
    token_key_name = models.CharField(max_length=255, null=True,blank=True,)
    auth_type = models.CharField(choices=AUTH_TYPES,max_length=15,default="no_auth")
    token_type = models.CharField(max_length=255, null=True,blank=True,)
    response = models.JSONField(
        null=True,
        blank=True,
    )
    created_by = models.ForeignKey(
        User,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="created_by",
    )
    updated_by = models.ForeignKey(
        User,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="updated_by",
    )

    class Meta:
        verbose_name = "TestCaseEnv"
        verbose_name_plural = "TestCaseEnvs"
        db_table = "testcase_environment"
        # unique_together = ('environment_name', 'project_id',)

    def __str__(self):
        return f"{self.title}"



class ProjectEnvVar(TimeStampedModel):
    id = models.BigAutoField(primary_key=True, editable=False, db_column="proj_env_var_id")
    project = models.ForeignKey(
        Project, related_name="+", on_delete=models.CASCADE, db_column="project_id"
    )
    key = models.CharField(max_length=255)

    class Meta:
        verbose_name = "Project Environment Variable"
        verbose_name_plural = "Project Environment Variables"
        db_table = "proj_env_variable"

    def __str__(self):
        return self.key


class TestEnvConfig(TimeStampedModel):
    id = models.BigAutoField(
        primary_key=True, editable=False, db_column="env_config_id"
    )
    test_env = models.ForeignKey(
        TestCaseEnv,
        related_name="env_keys",
        on_delete=models.CASCADE,
        db_column="test_environment_id",
    )
    proj_var = models.ForeignKey(
        ProjectEnvVar,
        related_name="+",
        on_delete=models.CASCADE,
        db_column="proj_env_var_id",
        blank=True,
        null=True
    )
    key_name = models.CharField(max_length=255, blank=True, null=True)
    key_value = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        verbose_name = "TestEnvConfig"
        verbose_name_plural = "TestEnvConfigs"
        db_table = "test_env_config"



class ProjectHeader(TimeStampedModel):
    id = models.BigAutoField(primary_key=True, editable=False, db_column="header_id")
    project = models.ForeignKey(
        Project, related_name="+", on_delete=models.CASCADE, db_column="project_id"
    )
    key = models.CharField(max_length=255)

    class Meta:
        verbose_name = "ProjectHeader"
        verbose_name_plural = "ProjectHeaders"
        db_table = "proj_header"

    def __str__(self):
        return self.key


class HeaderValues(TimeStampedModel):
    id = models.BigAutoField(
        primary_key=True, editable=False, db_column="header_value_id"
    )
    proj_header = models.ForeignKey(
        ProjectHeader,
        related_name="+",
        on_delete=models.CASCADE,
        db_column="project_header",
    )
    env = models.ForeignKey(
        TestCaseEnv,
        related_name="+",
        on_delete=models.CASCADE,
        db_column="environment",
    )
    value = models.CharField(max_length=255)

    class Meta:
        verbose_name = "HeaderValues"
        verbose_name_plural = "HeaderValuess"
        db_table = "proj_header_values"

    def __str__(self):
        return f"{self.proj_header.key}-{self.value}"

# ----------------

class ProcessImport(TimeStampedModel):
    TOOL_CHOICES = (
        ("ai", "AI Generated"),
        ("swagger", "Swagger"),
        ("postman", "Postman"),
        ("imported", "Imported"),
    )
    tool_type = models.CharField(
        choices=TOOL_CHOICES, max_length=30, blank=True, null=True
    )
    project = models.ForeignKey(
        Project,
        related_name="+",
        blank=True,
        null=True,
        on_delete=models.CASCADE,
        db_column="project_id",
    )
    # swagger_url = models.CharField(max_length=255,blank=True,null=True)
    data = models.JSONField(null=True,blank=True,)
    
    class Meta:
        verbose_name = "ProcessImport"
        verbose_name_plural = "ProcessImports"
        db_table = "process_import_test"

    # def __str__(self):
    #     return f"{self.testcasename}"


class TestCase(TimeStampedModel):
    TOOL_CHOICES = (
        ("ai", "AI Generated"),
        ("swagger", "Swagger"),
        ("postman", "Postman"),
        ("imported", "Imported"),
    )
    id = models.BigAutoField(primary_key=True, editable=False, db_column="testcase_id")
    # testcaseid = models.CharField(max_length=255)
    testid = models.UUIDField(default=uuid.uuid4,)
    testcasename = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    slug = models.SlugField(max_length=255, blank=True, null=True)
    test_status = models.ForeignKey(
        OrgStatus,
        null=True,
        blank=True,
        related_name="+",
        on_delete=models.CASCADE,
        db_column="org_status_id",
    )
    process_import = models.ForeignKey(
        ProcessImport,
        null=True,
        blank=True,
        related_name="+",
        on_delete=models.CASCADE,
        db_column="process_import_id",
    )
    project = models.ForeignKey(
        Project,
        related_name="+",
        blank=True,
        null=True,
        on_delete=models.CASCADE,
        db_column="project_id",
    )
    testcase_environment_id = models.ForeignKey(
        TestCaseEnv,
        null=True,
        blank=True,
        related_name="+",
        on_delete=models.CASCADE,
        db_column="testcase_environment_id",
    )
    priority_id = models.ForeignKey(
        Priority,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="priority_id",
    )
    domain = models.ForeignKey(
        Domain,
        null=True,
        blank=True,
        related_name="+",
        on_delete=models.CASCADE,
        db_column="domain",
    )
    postman_item = models.JSONField(null=True,blank=True,)
    req_body = models.JSONField(null=True,blank=True,)

    additional_param = models.JSONField(null=True,blank=True,)
    tag = models.ForeignKey(Tag, null=True, on_delete=models.SET_NULL)
    method = models.CharField(max_length=10, blank=True, null=True)
    tool_type = models.CharField(
        choices=TOOL_CHOICES, max_length=30, blank=True, null=True
    )
    source = models.CharField(max_length=255, blank=True, null=True)
    order_no = models.IntegerField(default=0)
    module_scenario = models.ForeignKey(
        AIModuleScenario,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="module_scenario_id",
    )
    comment = models.TextField(blank=True, null=True)
    created_by = models.ForeignKey(
        User,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="created_by",
    )
    updated_by = models.ForeignKey(
        User,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="updated_by",
    )

    class Meta:
        verbose_name = "TestCase"
        verbose_name_plural = "TestCases"
        db_table = "testcase"

        permissions = [
            ("import swagger", "Can import Swagger"),
            ("import postman", "Can import Postman"),
            ("import csv", "Can import CSV"),
            ("add input", "Can Add Inputs"),
        ]

    def __str__(self):
        return f"{self.testcasename}"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.testcasename)
        super().save(*args, **kwargs)


class TestCaseInput(TitleSlugDescriptionModel):

    id = models.BigAutoField(
        primary_key=True, editable=False, db_column="testcase_inputvalue_id"
    )
    summary = models.TextField(blank=True, null=True)
    test_status = models.CharField(max_length=30, blank=True, null=True)
    test_type = models.CharField(max_length=30, blank=True, null=True)
    testcase = models.ForeignKey(
        TestCase,
        related_name="test_case_inputs",
        on_delete=models.CASCADE,
        db_column="testcase_id",
    )
    req_body = models.JSONField(blank=True, null=True)
    additional_param = models.JSONField()
    result = models.JSONField(blank=True,null=True)

    def save(self, *args, **kwargs):
        if 'request' in self.additional_param:
            self.req_body = self.additional_param.get('request',{})
       
        super().save(*args, **kwargs)

    class Meta:
        verbose_name = "TestCaseInput"
        verbose_name_plural = "TestCaseInputs"
        db_table = "testcase_inputvalue"


class TestCaseExecution(models.Model):
    EXECUTION_TYPES = (
        ("scenario", "Scenario Tests"),
        ("api", "API"),
    )

    id = models.BigAutoField(
        primary_key=True, editable=False, db_column="testcase_execution_id"
    )
    testrun_id = models.UUIDField(default=uuid.uuid4)
    report_url = models.TextField(blank=True, null=True)
    tags = models.ManyToManyField(Tag, blank=True,null=True)
    method = models.CharField(max_length=10, blank=True, null=True)
    total_test_count = models.PositiveIntegerField(default=0)
    total_failed = models.PositiveIntegerField(default=0)
    env_id = models.ForeignKey(
        TestCaseEnv,
        related_name="+",
        blank=True,
        null=True,
        on_delete=models.CASCADE,
        db_column="environment_id",
    )
    start_date = models.DateTimeField(blank=True, null=True)
    end_date = models.DateTimeField(blank=True, null=True)
    status = models.CharField(max_length=55, blank=True, null=True)
    testcase = models.ForeignKey(TestCase, null=True, blank=True, on_delete=models.CASCADE)
    on_demand = models.BooleanField(default=False)
    project = models.ForeignKey(
        Project,
        related_name="+",
        blank=True,
        null=True,
        on_delete=models.CASCADE,
        db_column="project_id",
    )
    result = models.JSONField(blank=True, null=True)
    errors = models.JSONField(blank=True, null=True)

    exec_type = models.CharField(
        choices=EXECUTION_TYPES, max_length=30, blank=True, null=True, default="api"
    )
    created_by = models.ForeignKey(
        User,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        db_column="created_by",
    )

    class Meta:
        verbose_name = "TestCaseExecution"
        verbose_name_plural = "TestCaseExecutions"
        db_table = "testcase_execution"
        permissions = [
            ("run automation", "Can execute test cases"),
        ]



class ExecutionTagReport(TimeStampedModel):

    id = models.BigAutoField(
        primary_key=True, editable=False, db_column="tag_report_id"
    )
    execution_id = models.ForeignKey(
        TestCaseExecution,
        blank=True,
        null=True,
        related_name="module_reports",
        on_delete=models.CASCADE,
        db_column="execution_id",
    )
    tag = models.ForeignKey(
        Tag,
        blank=True,
        null=True,
        related_name="+",
        on_delete=models.CASCADE,
    )
    tags = models.ManyToManyField(Tag, blank=True,null=True)
    # total_tests = models.CharField(max_length=255)
    test_count = models.PositiveIntegerField(default=0)
    report_url = models.TextField()
    status = models.CharField(max_length=55, blank=True, null=True)
    result = models.JSONField()
   

    class Meta:
        verbose_name = "ExecutionTagReport"
        verbose_name_plural = "ExecutionTagReports"
        db_table = "execution_tag_report"

# class TestCaseResult(TimeStampedModel):

#     id = models.BigAutoField(
#         primary_key=True, editable=False, db_column="testCase_result_id"
#     )
#     execution_id = models.ForeignKey(
#         TestCaseExecution,
#         blank=True,
#         null=True,
#         related_name="+",
#         on_delete=models.CASCADE,
#         db_column="execution_id",
#     )
#     response_time = models.CharField(max_length=255)
#     result = models.JSONField()
#     testcase_status_id = models.ForeignKey(
#         OrgStatus,
#         related_name="+",
#         on_delete=models.CASCADE,
#         db_column="testcase_status_id",
#     )

#     class Meta:
#         verbose_name = "TestCaseResult"
#         verbose_name_plural = "TestCaseResult"
#         db_table = "testCase_result"

# ---------------------PHASE-2------------


class JiraTicket(TitleSlugDescriptionModel, TimeStampedModel):
    ticket_id = models.CharField(max_length=255, unique=True)
    jira_config = models.ForeignKey(
        JiraConfig, related_name="tickets", on_delete=models.CASCADE
    )
    status = models.ForeignKey(OrgStatus, on_delete=models.CASCADE)
    priority = models.ForeignKey(Priority, on_delete=models.CASCADE)
    assignee = models.ForeignKey(
        User,
        related_name="assigned_tickets",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    project = models.ForeignKey(
        Project,
        related_name="+",
        blank=True,
        null=True,
        on_delete=models.CASCADE,
        db_column="project_id",
    )

    def __str__(self):
        return f"{self.ticket_id} - {self.title}"

    class Meta:
        verbose_name = "Jira Ticket"
        verbose_name_plural = "Jira Tickets"
        db_table = "jira_ticket"


class TestCaseDefect(TimeStampedModel):

    id = models.BigAutoField(
        primary_key=True, editable=False, db_column="testcase_defect_id"
    )
    summary = models.CharField(max_length=255)
    description = models.CharField(max_length=255)
    typeofbug = models.CharField(max_length=255)
    serverity = models.ForeignKey(Priority, on_delete=models.CASCADE)
    jira_ticket = models.ForeignKey(
        JiraTicket,
        related_name="defects",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    reported_by = models.ForeignKey(
        User, related_name="reported_defects", on_delete=models.SET_NULL, null=True
    )

    class Meta:
        verbose_name = "TestCase Defect"
        verbose_name_plural = "TestCase Defects"
        db_table = "testcase_defect"
