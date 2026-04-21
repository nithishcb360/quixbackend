from django.contrib import admin

from testapp.models import ExecutionTagReport, ProcessImport, Project, ProjectEnvVar, ProjectMember,TestCase,TestCaseEnv,TestCaseInput, ProjectHeader, TestEnvConfig,TestCaseExecution, AIModule, AIModuleScenario

# Register your models here.

class ProjectMemberInline(admin.TabularInline):
    model = ProjectMember
    extra = 1

@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    inlines = [ProjectMemberInline]
    search_fields = (
        "title",
        "slug",
    )
    list_display_links = ("id", "title")
    list_display = (
        "id",
        "title",
        "slug",
        "team_size",
        "testcase_count", 
        "tenant",
        "proj_mngr", 
        "test_mngr",
        "domain",
        "platform_id",
        "start_date", 
        "created_by",
        "updated_by", 
    )
    list_filter = (
        "tenant",
        "domain",
        "platform_id",
    )
    ordering = ("created",)

class TestCaseInputInline(admin.TabularInline):
    model = TestCaseInput
    extra = 1
@admin.register(TestCase)
class TestCaseAdmin(admin.ModelAdmin):
    inlines = [TestCaseInputInline]
    search_fields = (
        "testcasename",
    )
    list_display_links = ("id", "testcasename")
    list_display = (
       "id",
        "testcasename",
        "tag",
        "project",
        "method",
        "tool_type",
        "source",
        "order_no",
        "test_status",
        "priority_id",
        # "testcase_environment_id",
        # "domain",
        # "req_body",
        # "additional_param",
        "module_scenario",
        "comment",
    )
    list_filter = (
        "project",
        "tool_type",
        "method",
        "tag",
    )
    ordering = ("order_no",)


class TestEnvConfigInline(admin.TabularInline):
    model = TestEnvConfig
    extra = 1



@admin.register(TestCaseEnv)
class TestCaseEnvAdmin(admin.ModelAdmin):
    inlines = [TestEnvConfigInline]
    search_fields = (
        "title",
        "slug",
    )
    list_display_links = ("id", "title")
    list_display = (
        "id",
        "title",
        "slug",
        "project_id", 
        "base_url", 
        "login_url", 
        "payload", 
        "token_key_name", 
        "auth_type", 
        "token_type", 
        "response", 
        "created_by",
        "updated_by", 
    )
    list_filter = (
        "project_id",
        "auth_type",
        "token_type",
    )
    ordering = ("created",)
    
# admin.site.register(TestCase)
# admin.site.register(TestCaseEnv)
admin.site.register(TestCaseInput)

admin.site.register(TestEnvConfig)
admin.site.register(ProjectHeader)
admin.site.register(TestCaseExecution)
admin.site.register(ExecutionTagReport)
admin.site.register(AIModule)
admin.site.register(AIModuleScenario)
admin.site.register(ProjectEnvVar)
admin.site.register(ProcessImport)
