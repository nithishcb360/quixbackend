import os
from master.models import Tag
import uuid

from slugify import slugify

from quix_automation_api import settings
from testapp.models import ProcessImport, Project, ProjectEnvVar, ProjectHeader, TestCase
from utils.common_utils import get_project_folder_name
from utils.karate_utils import (
    generate_testcase_input,
    move_testcase_data_to_local,
    move_testcase_data_to_remote,
)
from django.db import IntegrityError

from utils.file_manager import RemoteFileManager

class BaseTestCaseCreator:
    def __init__(self, project, tool_type, source, env_keys=[]):
        self.project = project
        self.tool_type = tool_type
        self.source = source
        self.env_keys = env_keys

    def _get_records_count(self):
        return {"rec_to_add_count": self.rec_to_add_count, "rec_to_update_count": self.rec_to_update_count}
    
    def _get_existing_tests(self, method):
        existing_tests = TestCase.objects.filter(
            project=self.project,
            method=method,
            tool_type=self.tool_type,
        )
        existing_tests_dict = {
            testcase.additional_param.get("path"): testcase for testcase in existing_tests
        }
        return existing_tests_dict
    
    def _get_existing_tests_all_methods(self):
        existing_tests = TestCase.objects.filter(
            project=self.project,
            # method=method,
            tool_type=self.tool_type,
        )
        existing_tests_dict = {
            f"{testcase.method.lower()}-{testcase.additional_param.get('path')}": testcase for testcase in existing_tests
        }
        return existing_tests_dict
    
    def store_env_keys(self):
        # default_keys = ["bearer","token"]
        for key in self.env_keys:
            ProjectEnvVar.objects.create(key=key, project=self.project)

    def store_proj_headers(self,headers_keys):
        for req_header in headers_keys:
            ProjectHeader.objects.get_or_create(project=self.project, key=req_header)

    def _get_headers(self, test_params):
        req_headers_keys = []
        for param in test_params:
            header_keys = param.get("header", {}).keys()
            for header in header_keys:
                if header.lower() not in req_headers_keys and header.lower() not in [
                    "accept",
                    "content-type",
                ]:
                    req_headers_keys.append(header)
        return req_headers_keys
    
    def create_tags(self, folder_name):
        if "/" in folder_name:
            parent_name, child_name = folder_name.split("/", 1)
        else:
            parent_name = folder_name
            child_name = None
        try:
            parent_tag, parent_created = Tag.objects.get_or_create(
                title=parent_name, project=self.project
            )

            if child_name:
                tag, child_created = Tag.objects.get_or_create(
                    title=child_name, parent=parent_tag, project=self.project
                )
            else:
                tag = parent_tag
        except IntegrityError as e:
            print("Error creating tags:", e)
            parent_tag = Tag.objects.get(title=parent_name, project=self.project)
            if child_name:
                tag = Tag.objects.get(title=child_name, parent=parent_tag, project=self.project)
            else:
                tag = parent_tag

        return tag


class TestCaseCreator(BaseTestCaseCreator):
    def __init__(self, project, tool_type, source, env_keys=[]):
        self.project = project
        self.tool_type = tool_type
        self.source = source
        self.env_keys = env_keys

    # def _get_records_count(self):
    #     return {"rec_to_add_count":self.rec_to_add_count,"rec_to_update_count":self.rec_to_update_count}
    
    # def _get_existing_tests(self, method):
    #     existing_tests = TestCase.objects.filter(
    #         project=self.project,
    #         method=method,
    #         tool_type=self.tool_type,
    #     )
    #     existing_tests_dict = {
    #         testcase.additional_param.get("host"): testcase for testcase in existing_tests
    #     }
    #     return existing_tests_dict
    
    # def store_env_keys(self):
    #     # default_keys = ["bearer","token"]
    #     for key in self.env_keys:
    #         ProjectEnvVar.objects.create(key=key,project=self.project)


    # def create_tags(self, folder_name):
    #     if "/" in folder_name:
    #         parent_name, child_name = folder_name.split("/", 1)
    #     else:
    #         parent_name = folder_name
    #         child_name = None
    #     try:

    #         parent_tag, parent_created = Tag.objects.get_or_create(
    #             title=parent_name, tenant=self.project.tenant
    #         )

    #         if child_name:
    #             tag, child_created = Tag.objects.get_or_create(
    #                 title=child_name, parent=parent_tag, tenant=self.project.tenant
    #             )
    #         else:
    #             tag = parent_tag
    #     except IntegrityError as e:
    #         print("Error creating tags:", e)
    #         parent_tag = Tag.objects.get(title=parent_name, tenant=self.project.tenant)
    #         if child_name:
    #             tag = Tag.objects.get(title=child_name, parent=parent_tag, tenant=self.project.tenant)
    #         else:
    #             tag = parent_tag

    #     return tag
    
    def _upsert_testcases(self, test_params,method,process_import):
        rec_to_update = []
        rec_to_add = []
        existing_tests = self._get_existing_tests(method)
        
        for idx, param in enumerate(test_params):
            if self.tool_type == "swagger":
                param["host"] = param.get("path", "")

            host = param.get("host")
            add_params = param.copy()
            add_params.update({'path': add_params.pop('host',"")})
            if "auth" in add_params:
                add_params.pop("auth")
            if "status_code" not in add_params:
                add_params.update({"status_code":200})
            # Check if the host already exists in the existing tests dictionary
            folder_name = param.get("folder_name", "General") or "General"
            tag = self.create_tags(folder_name)
            req_body = param.get("request", {})
            if host in existing_tests:
                existing_test = existing_tests[host]
                existing_test.tag=tag
                existing_test.req_body=req_body
                existing_test.additional_param=add_params
                rec_to_update.append(existing_test)
            else:
                # If the host doesn't exist, create a new test case
                testcaseid = uuid.uuid4().hex
                testcasename = param.get("request_name", f"test case-{idx}")
                order_no = idx + 1
                rec_to_add.append(
                    TestCase(
                        project=self.project,
                        order_no=order_no,
                        slug=slugify(testcasename),
                        process_import=process_import,
                        testid=testcaseid,
                        testcasename=testcasename,
                        tag=tag,
                        req_body=req_body,
                        additional_param=add_params,
                        method=method,
                        tool_type=self.tool_type,
                        source=self.source,
                    )
                )

        # Bulk update for existing test cases
        if rec_to_update:
            TestCase.objects.bulk_update(rec_to_update, fields=["req_body","additional_param", "tag"])
        
        # Bulk create for new test cases
        if rec_to_add:
            TestCase.objects.bulk_create(rec_to_add, 100)
        return len(rec_to_add), len(rec_to_update)
       
    # def _get_headers(self, test_params):
    #     req_headers_keys = []
    #     for param in test_params:
    #         header_keys = param.get("header", {}).keys()
    #         for header in header_keys:
    #             if header.lower() not in req_headers_keys and header.lower() not in [
    #                 "accept",
    #                 "content-type",
    #             ]:
    #                 req_headers_keys.append(header)
    #     return req_headers_keys

    def create_testcases(self, test_params, method,process_import):
        self.method = method
        add_count, up_count = self._upsert_testcases(test_params,method,process_import)

        # Get all headers and create ProjectHeader objects if they don't exist
        req_headers_keys = self._get_headers(test_params)
        for req_header in req_headers_keys:
            ProjectHeader.objects.get_or_create(project=self.project, key=req_header)

        return add_count, up_count
    

class TestCaseService:
    def __init__(self, project):
        self.project = project

    def delete_remote_files(self):
        if settings.CONNECT_TO_REMOTE:
            try:
                remote_manager = RemoteFileManager()
                remote_manager.connect()
                print("Deleting remote files...")
                self._delete_remote_directories(remote_manager)
                print("Deleted remote files...")
            except Exception as e:
                print(e, "error")
            finally:
                remote_manager.disconnect()

    def _delete_remote_directories(self, remote_manager):
        client_name = self.project.tenant.name
        data_directory = os.path.join(
            settings.WORKSPACE_PATH,
            get_project_folder_name(client_name, self.project.title),
            "src/test/java/data/",
        )
        remote_manager.delete_all_files_in_remote_directory(
            data_directory, ["environmentDetails.json"]
        )

        payloads_directory = os.path.join(
            settings.WORKSPACE_PATH,
            get_project_folder_name(client_name, self.project.title),
            "src/test/java/jsonPayloads/",
        )
        remote_manager.delete_all_files_in_remote_directory(payloads_directory, [])


def process_testcase_files(proj_id):
    # # Handle the CSV generation for different methods
    generate_testcase_input(proj_id)

    # # Move the test case data to the appropriate location
    if settings.CONNECT_TO_REMOTE:
        move_testcase_data_to_remote(proj_id)
    else:
        move_testcase_data_to_local(proj_id)


def persist_parsed_data(json_data, tool_type, source, proj_id, env_keys=[]):
    project_ins = Project.objects.get(id=int(proj_id))
    test_case_creator = TestCaseCreator(project_ins, tool_type, source, env_keys)
    test_case_creator.store_env_keys()
    # test_case_service = TestCaseService(project_ins)
    # process_import = ProcessImport.objects.create(project=project_ins,data=json_data,tool_type=tool_type)
    process_import = ProcessImport.objects.create(project=project_ins,tool_type=tool_type)
    # test_case_service.delete_remote_files()

    counts = {
        "post": {"added": 0, "updated": 0},
        "get": {"added": 0, "updated": 0},
        "put": {"added": 0, "updated": 0},
        "delete": {"added": 0, "updated": 0},
        "patch": {"added": 0, "updated": 0},
        "total": {"added": 0, "updated": 0},
    }

    # Create test cases for each HTTP method and update the counts
    methods = ["post", "get", "put", "delete", "patch"]
    for method in methods:
        added, up_count = test_case_creator.create_testcases(json_data.get(method, []), method, process_import)
        counts[method]["added"] = added
        counts[method]["updated"] = up_count
        
        counts["total"]["added"] += added
        counts["total"]["updated"] += up_count

    process_testcase_files(proj_id)

    return counts
    

    # print("Added records", test_case_creator._get_records_count().get("rec_to_add_count"))
    # print("Updated records", test_case_creator._get_records_count().get("rec_to_update_count"))




class ImportedTestCaseCreator(BaseTestCaseCreator):
    def __init__(self, project, tool_type, source, env_keys=[]):
        self.project = project
        self.tool_type = tool_type
        self.source = source
        self.env_keys = env_keys
    
    def _upsert_testcases(self, test_params):
        rec_to_update = []
        rec_to_add = []
        existing_tests = self._get_existing_tests_all_methods()
        headers = []
        for idx, param in enumerate(test_params):
            # Check if the host already exists in the existing tests dictionary
            folder_name = param.get("folder_name", "General") or "General"
            tag = self.create_tags(folder_name)
            add_params = param.get("additional_param",{})
            req_body = param.get("req_body", {})
            host = add_params.get("path")
            method = param.get("method","")
            path_key = f"{method.lower()}-{host}"
            header = add_params.get("header",{})
            headers.extend(dict(header).keys())
            if path_key in existing_tests:
                existing_test = existing_tests[path_key]
                existing_test.tag=tag
                existing_test.description=param.get("description")
                existing_test.req_body=req_body
                existing_test.additional_param=add_params
                rec_to_update.append(existing_test)
            else:
                # If the host doesn't exist, create a new test case
                testcaseid = uuid.uuid4().hex
                testcasename = param.get("testcasename", f"test case-{idx}")
                order_no = idx + 1
                rec_to_add.append(
                    TestCase(
                        project=self.project,
                        order_no=order_no,
                        slug=slugify(testcasename),
                        description=param.get("description"),
                        testid=testcaseid,
                        testcasename=testcasename,
                        tag=tag,
                        req_body=req_body,
                        additional_param=add_params,
                        method=method,
                        tool_type=self.tool_type,
                        source=self.source,
                    )
                )

        # Bulk update for existing test cases
        if rec_to_update:
            TestCase.objects.bulk_update(rec_to_update, fields=["description","req_body","additional_param", "tag"])
        
        # Bulk create for new test cases
        if rec_to_add:
            TestCase.objects.bulk_create(rec_to_add, 100)

        self.store_proj_headers(headers)
        
        return len(rec_to_add), len(rec_to_update)

def persist_imported_testcases(test_data,tool_type, source, proj_id):
    project_ins = Project.objects.get(id=int(proj_id))
    test_creator = ImportedTestCaseCreator(project_ins,tool_type,source)
    test_creator._upsert_testcases(test_data)

    process_testcase_files(proj_id)

    return {}