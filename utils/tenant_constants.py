tenant_model_names = [
            "user",
            "tenantgroup",
            "project",
            # "testenv",
            "testcase",
            "testexecution",
            "tenant",
            # "plan",
            # "planfeature",
            # "tag",
            # "projectmember",
            "testcaseenv",
            "testcaseexecution",
            # "testcaseresult",
            # "projectenvvar",
            # "jiraticket",
            # "domain",
            # "orgstatus",
            # "country",
            # "platform",
            # "designation",
            # "priority",
            # "orglabel",
            # "aimodule",
            # "aimodulescenario",
            # "testenvconfig",
            # "projectheader",
            # "headervalues",
            # "testcaseinput",
            # "testcasedefect"
            
        ]

#should add permission code names that are excluded from admin modals
tenant_exclude_permissions = [
    # tenant
    "add_tenant",
    "change_tenant",
    "delete_tenant",
    # plan
    "add_plan",
    "change_plan",
    "delete_plan",
    # planfeature
    "add_planfeature",
    "change_planfeature",
    "delete_planfeature",
    # testexecution
    "add_testcaseexecution",
    "change_testcaseexecution",
    "delete_testcaseexecution",
    # projectmember
    "add_projectmember",
    "change_projectmember",
    "delete_projectmember",

]




CONTENT_TYPE_DISPLAY_NAME = {
        "tenantgroup":"User Roles",
        "user":"User",
        "tenant":"Tenant",
        "project":"Project",
        "testcase":"TestCase",
        "testcaseenv": "Environment",
        "testcaseexecution": "Execution"
    }