from django.urls import path

from testapp.import_views import ImportCSVView, ImportPostmanView, ImportSwaggerView, ImportTestInputsCSVView

from . import views

urlpatterns = [
    # path("projectchoices/", views.ProjectChoiceAPI.as_view(), name="project-choices"),
    path("projects/", views.ProjectListAPI.as_view(), name="project-list-create"),
    path("projects/<int:pk>/", views.ProjectDetailAPI.as_view(), name="project-detail"),
    path(
        "projects/<int:pk>/members/",
        views.ProjectMemberApi.as_view(),
        name="project-assignee",
    ),
    # TestCaseEnvListAPI
    # path(
    #     "test/env/<int:project_id>/",
    #     views.TestCaseEnvListAPI.as_view(),
    #     name="test-case-env-list-create",
    # ),
    # path(
    #     "test/env/<int:project_id>/<int:pk>/",
    #     views.TestCaseEnvDetailAPI.as_view(),
    #     name="test-case-env-detail",
    # ),
    path(
        "project/env/keys/<int:project_id>/",
        views.ProjectEnvVarView.as_view(),
        name="project-env-keys",
    ),
    path(
        "testcase/env/<int:project_id>/",
        views.TestCaseEnvListAPI.as_view(),
        name="test-case-env-list-create",
    ),
    path(
        "testcase/env/<int:project_id>/<int:pk>/",
        views.TestCaseEnvDetailAPI.as_view(),
        name="test-case-env-detail",
    ),
    # TestCase
    path(
        "testcase/<int:project_id>/",
        views.TestCaseListAPI.as_view(),
        name="test-case-list-create",
    ),
    path(
        "testcase/<int:project_id>/<int:pk>/",
        views.TestCaseDetailAPI.as_view(),
        name="test-case-detail",
    ),
    path('testcase/<int:project_id>/<int:pk>/input/', ImportTestInputsCSVView.as_view(), name='import-add-input-csv-test'),
    path(
        "tests/<int:project_id>/postman/",
        ImportPostmanView.as_view(),
        name="import-postman-test-cases",
    ),
    path(
        "tests/<int:project_id>/swagger/",
        ImportSwaggerView.as_view(),
        name="import-swagger-test-cases",
    ),
    path(
        "tests/<int:project_id>/execute/",
        views.TestExecution.as_view(),
        name="testcase-execution",
    ),
    path('tests/<int:project_id>/importcsv/', ImportCSVView.as_view(), name='import-csv-test-cases'),
    # AIModule
    path(
        "modules/",  # for get/post modules and scenarios
        views.AIModuleListAPI.as_view(),
        name="aimodule-list-create",
    ),
    path(
        "modules/<int:pk>/", # for get/put/delete modules and scenarios
        views.AIModuleDetailAPI.as_view(),
        name="aimodule-detail",
    ),
    path(
        "modulelist/", #modules only
        views.AIModuleGetAPI.as_view(),
        name="aimodule-list",
    ),
    path(
        "modules/scenarios/", #Scenarios only
        views.AIModuleScenarioGetAPI.as_view(),
        name="aimodule-list",
    ),
    path(
        "test/<int:project_id>/endpoints/", #Scenarios only
        views.GroupedTestCaseList.as_view(),
        name="new-testcase-list",
    ),
    path(
        "test/<int:project_id>/script/<int:pk>/", #get Scenarios only
        views.FetchTestScript.as_view(),
        name="get-test-script",
    ),
    
    path(
        "test/<int:project_id>/testcase/<int:test_id>/details/", #Scenarios only
        views.GroupedTestInputList.as_view(),
        name="new-testinput-list",
    ),
    path(
        "test/<int:project_id>/testcase/<int:test_id>/details/<int:pk>/", #Scenarios only
        views.GroupedTestInputDetail.as_view(),
        name="new-testinput-detail",
    ),
    path(
        "test/<int:project_id>/generate-test-cases/<int:pk>/", #generate testcases only
        views.GenerateTests.as_view(),
        name="generate-tests",
    ),
    
]
