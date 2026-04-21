import csv
import json
import os
from collections import defaultdict
from urllib.parse import urlparse

from utils.common_utils import (
    extract_values_from_json,
    get_key_values,
    get_keys,
    get_project_folder_name,
    prepare_data_format,
    replace_hyphen,
    replace_payload_vals,
)
from utils.file_manager import LocalFileManager, RemoteFileManager
from django.conf import settings
from slugify import slugify

from quix_automation_api.settings import BASE_DIR
from testapp.models import Project, ProjectHeader, TestCase, TestCaseInput

from concurrent.futures import ThreadPoolExecutor

# def process_json_in_parallel(proj_id):
#     with ThreadPoolExecutor(max_workers=10) as executor:
#         executor.map(process_testcase_files, proj_id)


def generate_testcase_input(proj_id):
    """
    General method to generate input for test cases based on the Tags
    """
    # Extract common project data
    project_ins = Project.objects.get(id=int(proj_id))
    client_name = project_ins.tenant.name
    parent_dir = os.path.dirname(BASE_DIR)

    # Prepare paths
    src_feature_folder = os.path.join(
        parent_dir,
        f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java/testSuit",
    )
    src_payloads_folder = os.path.join(
        parent_dir,
        f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java/jsonPayloads",
    )
    src_data_folder = os.path.join(
        parent_dir,
        f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java/data",
    )
    os.makedirs(src_feature_folder, exist_ok=True)
    os.makedirs(src_payloads_folder, exist_ok=True)
    os.makedirs(src_data_folder, exist_ok=True)

    test_inp_dict = _get_test_inputs(proj_id)

    keys_list = ProjectHeader.objects.filter(project_id=int(proj_id)).values_list(
        "key", flat=True
    )
    headers_list = list(keys_list)
    slug_headers = [replace_hyphen(header) for header in headers_list]
    feature_header_variables = _generate_feature_header(slug_headers)

    #     # Write initial feature file content
    #     with open(feature_file_path, "w") as feature_file:
    #         feature_file.write(f"""@all @{method.lower()}
    # Feature: {method} API demo\n\n
    #                Background:\n
    #                {feature_header_variables}
    #         """)

    # Loop through test cases and generate necessary files
    # test_cases = TestCase.objects.filter(project=project_ins, method__iexact=method)
    test_cases = TestCase.objects.filter(project=project_ins)
    folder_names = list(
        test_cases.values_list(
            "tag__slug",
            "tag__parent__slug",
        ).distinct()
    )

    for sub_tag, parent_tag in folder_names:
        # feature_file_path = os.path.join(src_feature_folder, f"{method.capitalize()}.feature")
        feature_file_path = os.path.join(src_feature_folder, f"{sub_tag}.feature")

        with open(feature_file_path, "w") as feature_file:
            feature_file.write(
                f"""@all {f'@{parent_tag} ' if parent_tag else ''} @{sub_tag}
Feature: {sub_tag} API demo\n\n  
        Background:\n    
        * print baseUrl
        * configure headers = read('classpath:../configurations/header.js')
   
                """
            )
        filtered_testcases = test_cases.filter(tag__slug=sub_tag)
        for test_case in filtered_testcases:
            if test_case.method.lower() == "delete":
                continue
            if test_case and test_case.additional_param:
                _generate_testcase(
                    test_case,
                    sub_tag,
                    parent_tag,
                    test_inp_dict,
                    test_case.method,
                    src_payloads_folder,
                    src_data_folder,
                    feature_file_path,
                    headers_list,
                )


def _get_test_inputs(proj_id):
    """
    Helper function to get test inputs from the database.
    """
    test_inp_dict = defaultdict(list)
    test_input_qs = TestCaseInput.objects.filter(testcase__project_id=int(proj_id))
    for test_inp in test_input_qs:
        test_inp_dict[test_inp.testcase.id].append(test_inp)
    return test_inp_dict


def _generate_feature_header(slug_headers):
    """
    Helper function to generate feature header variables for the .feature file.
    """
    prefix = " " * 26
    return "".join(
        [f"* def {header} = headers.{header} \n {prefix}" for header in slug_headers]
    )


def _generate_testcase(
    test_case,
    sub_tag,
    parent_tag,
    test_inp_dict,
    method,
    src_payloads_folder,
    src_data_folder,
    feature_file_path,
    headers_list,
):
    """
    Helper function to generate files for a specific test case.
    """
    test_input = test_inp_dict.get(test_case.id, [])
    req_params = test_case.additional_param or {}
    headers = req_params.get("header", {})
    header_keys = list(headers.keys())

    # Process headers and request data
    headers_json = _process_headers(header_keys, headers)
    req_data = test_case.req_body
    req_data = _normalize_request_data(req_data)
    # testcasename = test_case.testcasename
    status_code=None
    if method.lower() == "get":
        params = req_params.get("params", {})
        csv_file_name = (
            f"{method.capitalize()}_csv_{test_case.testid}_{test_case.id}.csv"
        )
        csv_file_path = _write_get_csv_payload(
            test_case, req_params, headers_json, src_data_folder, csv_file_name,test_input
        )

        # Generate scenario for feature file
        scenario = generate_get_scenario(
            test_case, params, sub_tag, parent_tag, method, csv_file_name
        )

    else:
        # Generate file paths for payloads and data
        json_file_name = f"{method.capitalize()}_{test_case.testid}_{test_case.id}.json"
        json_file_path = _write_json_payload(
            req_data, src_payloads_folder, json_file_name
        )

        csv_file_name = (
            f"{method.capitalize()}_csv_{test_case.testid}_{test_case.id}.csv"
        )
        csv_file_path = _write_csv_payload(
            test_case,
            req_params,
            req_data,
            headers_json,
            src_data_folder,
            csv_file_name,
            status_code,
            test_input
        )

        # Generate scenario for feature file
        scenario = _generate_scenario(
            test_case,
            sub_tag,
            parent_tag,
            method,
            json_file_name,
            csv_file_name,
            req_params,
        )

    # Append scenario to feature file
    with open(feature_file_path, "a") as feature_file:
        feature_file.write(scenario)


def _process_headers(header_keys, headers):
    """
    Helper function to process headers.
    """
    generic_headers = {}
    if "Content-Type" in header_keys:
        generic_headers["Content-Type"] = headers.get("Content-Type", "")
        header_keys.remove("Content-Type")
    if "Accept" in header_keys:
        generic_headers["Accept"] = headers.get("Accept", "")
        header_keys.remove("Accept")

    return {
        header: f"#({replace_hyphen(header)})" for header in header_keys
    } | generic_headers


def _normalize_request_data(req_data):
    """
    Normalize request data to handle list and dict cases.
    """
    if (
        isinstance(req_data, list)
        and len(req_data) > 0
        and isinstance(req_data[0], dict)
    ):
        return req_data[0]
    elif isinstance(req_data, list) and len(req_data) > 0:
        return {}
    return req_data

def clean_json(data):
    if isinstance(data, dict):
        # If it's a dictionary, recursively clean each key-value pair
        return {key: clean_json(value) for key, value in data.items()}
    elif isinstance(data, list):
        # If it's a list, clean each element
        return [clean_json(item) for item in data]
    elif isinstance(data, str):
        # Remove the first word before the first underscore in the string
        if data.startswith("#("):
            split_data = data[2:].split("_", 1)  # Split only at the first underscore
            if len(split_data) > 1:
                return f"#({split_data[1]}"
        return data
    else:
        # If it's another datatype, return as is
        return data

def _write_json_payload(req_data, src_payloads_folder, json_file_name):
    """
    Helper function to write JSON payload to a file.
    """
    file_path = os.path.join(src_payloads_folder, json_file_name)
    payload_data = {}
    if req_data:
        payload_data = prepare_data_format(req_data)
    with open(file_path, "w") as json_file:
        json.dump(payload_data, json_file, indent=4)
    return file_path


def _write_get_csv_payload(
    test_case, req_params, headers_json, src_data_folder, csv_file_name,test_input
):
    csv_file_path = os.path.join(src_data_folder, csv_file_name)
    with open(csv_file_path, "w", newline="") as csvfile:
        writer = csv.writer(csvfile)
        url = req_params.get("path", "")
        params = req_params.get("params", {})
        headers = req_params.get("header", {})
        header_keys = list(headers.keys())
        parsed_url = urlparse(url)
        def_status_code=200
        # print(test_case.additional_param,'test_case.additional_param')
        status_code = test_case.additional_param.get("status_code",def_status_code) if test_case.additional_param else None

        if params:
            params = {**params}
            writer.writerow(["testcaseno", "path", "params", "headers","statusCode"])
            writer.writerow(
                [test_case.testcasename, parsed_url.path, params, headers_json,status_code]
            )
            if test_input:
                keys = get_keys(test_input[0].additional_param.get("params", {})) if  test_input[0].additional_param.get("params", {}) else []
                for entry in test_input:
                    # row_params = [entry.additional_param.get("params", {}).get(key) for key in params.keys() if key in entry.additional_param.get("params", {})]
                    # if not row_params or all(v is None for v in row_params):
                    #     row_params = [''] * len(keys)

                    row_params = entry.additional_param.get("params",{})
                    row = [
                        entry.title,
                        parsed_url.path
                    ] + [row_params] + [headers_json, entry.additional_param.get("status_code",status_code) if entry.additional_param else status_code]
                    writer.writerow(row)
        else:
            writer.writerow(["testcaseno", "path", "headers","statusCode"])
            writer.writerow([test_case.testcasename, parsed_url.path, headers_json,status_code])
            if test_input:
                for entry in test_input:
                    row = [
                        entry.title,
                        parsed_url.path
                    ] + [headers_json, entry.additional_param.get("status_code",status_code) if entry.additional_param else status_code]
                    writer.writerow(row)

    return csv_file_path


# def _write_csv_payload(
#     test_case, req_params, req_data, headers_json, src_data_folder, csv_file_name,status_code,test_input
# ):
#     """
#     Helper function to write CSV payload to a file.
#     """
#     csv_file_path = os.path.join(src_data_folder, csv_file_name)
#     with open(csv_file_path, "w", newline="") as csvfile:
#         writer = csv.writer(csvfile)
#         url = req_params.get("host", "")
#         parsed_url = urlparse(url)
#         if (
#             req_params.get("request_type", "") == "formdata"
#             and len(req_params.get("request", {}).keys()) == 1
#         ):
#             # scenario = _generate_scenario(test_case, req_data, headers_json, csv_file_name)
#             writer.writerow(["testcaseno", "path", "fieldkey", "fieldvalue", "headers","statusCode"])
#             req_dt = list(req_data.items())[0]
#             row = (
#                 [test_case.testcasename, parsed_url.path]
#                 + list(req_dt)
#                 + list(headers_json,) + [status_code,]
#             )
#             writer.writerow(row)
#         else:
#             all_keys = get_keys(req_data)
#             # scenario = _generate_scenario(test_case, req_params, headers_json, all_keys)
#             # writer.writerow(["testcaseno", "path"] + list(all_keys) + ["headers","statusCode"])
#             if test_input:
#                 #  needs to fix key json from testinputs
#                 keys = [
#                     key
#                     for key in test_input[0].req_body.keys()
#                     if test_input[0].req_body
#                 ]
#                 header = ["testcaseno", "path"] + list(keys) + ["headers","statusCode"]
#             else:
#                 header = ["testcaseno", "path"] + list(all_keys) + ["headers","statusCode"]
#             # Write the header
#             writer.writerow(header)
#             if test_input:
#                 for entry in test_input:
#                     test_name = entry.title
#                     row = (
#                         [
#                             test_name,
#                             parsed_url.path,
#                         ]
#                         + [
#                             entry.req_body[key]
#                             for key in keys
#                             if key in entry.req_body
#                         ]
#                         + [headers_json]
#                     )
#                     writer.writerow(row)
#             else:
#                 row = (
#                     [test_case.testcasename, parsed_url.path]
#                     + get_key_values(req_data)
#                     + [headers_json,] + [status_code,]
#                 )
#                 writer.writerow(row)
#     return csv_file_path

def _write_csv_payload(
    test_case, req_params, req_data, headers_json, src_data_folder, csv_file_name, status_code, test_input
):
    """
    Helper function to write CSV payload to a file.
    """
    # Get the CSV file path
    csv_file_path = os.path.join(src_data_folder, csv_file_name)

    # Parse URL
    url = req_params.get("path", "")
    parsed_url = urlparse(url)

    # Determine if the file already exists to handle header writing
    file_exists = os.path.isfile(csv_file_path)
    if file_exists:
        os.remove(csv_file_path)
    # Open CSV file for writing
    with open(csv_file_path, mode="w", newline="") as csvfile:
        writer = csv.writer(csvfile)

        # if not file_exists:
        if req_params.get("request_type", "") == "formdata" and len(req_params.get("request", {}).keys()) == 1:
            # Write the header for formdata type request
            writer.writerow(["testcaseno", "path", "fieldkey", "fieldvalue", "headers", "statusCode"])
        else:
            # Write the header for general requests
            if test_input:
                keys = get_keys(test_input[0].req_body) if  test_input[0].req_body else []
                # print(keys,'keyss')
                # keys = [
                #     key
                #     for key in test_input[0].req_body.keys()
                #     if test_input[0].req_body is not None
                # ]
                header = ["testcaseno", "path"] + list(keys) + ["headers", "statusCode"]
            else:
                all_keys = get_keys(req_data)
                # print(all_keys,'all_keys')
                header = ["testcaseno", "path"] + list(all_keys) + ["headers", "statusCode"]
            writer.writerow(header)

        # Handle writing for formdata request type
        if req_params.get("request_type", "") == "formdata" and len(req_params.get("request", {}).keys()) == 1:
            req_dt = list(req_data.items())[0]
            if test_case.additional_param:
                row = [
                    test_case.testcasename, 
                    parsed_url.path
                ] + list(req_dt) + list(headers_json) + [test_case.additional_param.get("status_code",status_code) if test_case.additional_param else status_code]
            writer.writerow(row)
            if test_input:
                for entry in test_input:
                    # Assuming entry.req_body is a dictionary
                    if entry.req_body:
                        # row_params = [entry.req_body.get(key) for key in all_keys if key in entry.req_body]
                        row_params = get_key_values(entry.req_body,all_keys)
                        if not row_params or all(v is None for v in row_params):
                            row_params = [''] * len(all_keys)
                            if test_case.method.lower() =="get":
                                row_params = ['']

                        row = [
                            entry.title,
                            parsed_url.path
                        ] + row_params  + [headers_json, entry.additional_param.get("status_code",status_code) if entry.additional_param else status_code]
                        writer.writerow(row)
        else:
            # Handle writing for non-formdata requests
            all_keys = get_keys(req_data)
            # print(get_key_values(req_data),"value")
            if test_case.additional_param:
                row = [
                    test_case.testcasename,
                    parsed_url.path
                ] + get_key_values(req_data,all_keys) + [headers_json, test_case.additional_param.get("status_code",status_code) if test_case.additional_param else status_code]
                # print(row,'testcase row',req_data)
                writer.writerow(row)
            if test_input:
                for entry in test_input:
                    # Assuming entry.req_body is a dictionary
                    if entry.req_body:
                        # row_params = [entry.req_body.get(key) for key in all_keys if key in entry.req_body]
                        row_params = get_key_values(entry.req_body,all_keys)
                        if not row_params or all(v is None for v in row_params):
                            row_params = [''] * len(all_keys)
                            if test_case.method.lower() =="get":
                                row_params = ['']
                        # print(row_params,'row_params')
                        row = [
                            entry.title,
                            parsed_url.path
                        ] + row_params + [headers_json, entry.additional_param.get("status_code",status_code) if entry.additional_param else status_code]
                        # print(row,'row')
                        writer.writerow(row)
            # else:
            #     # Write for a single test input if no test_input is available
            #     row = [
            #         test_case.testcasename,
            #         parsed_url.path
            #     ] + get_key_values(req_data) + [headers_json, status_code]
            #     writer.writerow(row)

    return csv_file_path


def _generate_scenario(
    test_case, sub_tag, parent_tag, method, json_file_name, csv_file_name, req_params
):
    """
    Helper function to generate a scenario for the .feature file based on the method.
    """
    if req_params.get("request_type", "") == "formdata":
        return f"""
            #{test_case.id}
            #{test_case.testcasename}
            {f'@{parent_tag} ' if parent_tag else ''} @{sub_tag} @{method.lower()} @{test_case.id}
            Scenario Outline: <path>-<testcaseno>
            And header Content-Type = 'multipart/form-data; charset=utf-8'
                Given url baseUrl
                And path '<path>'
                * def fields = read('../jsonPayloads/{json_file_name}')
                And form fields fields
                When method {method.upper()}
                Then status <statusCode>
                And print response
            Examples:
            | read('../data/{csv_file_name}') |
        """
                # And match response.<field1> == "<value1>"
    else:
        return f"""
            #{test_case.id}
            #{test_case.testcasename}
            {f'@{parent_tag} ' if parent_tag else ''} @{sub_tag} @{method.lower()} @{test_case.id}
            Scenario Outline: <path>-<testcaseno>
            * print headers
                Given url baseUrl
                And path '<path>'
                * def requestBody = read('../jsonPayloads/{json_file_name}')
                And request requestBody
                When method {method.upper()}
                Then status <statusCode>
                And print response
            Examples:
            | read('../data/{csv_file_name}') |
        """
                # And match response.<field1> == "<value1>"


def generate_get_scenario(
    test_case, params, sub_tag, parent_tag, method, csv_file_name
):
    if params:
        return f"""
                #{test_case.id}
                #{test_case.testcasename}
                {f'@{parent_tag} ' if parent_tag else ''} @{sub_tag} @{method.lower()} @{test_case.id}
                Scenario Outline: <testcaseno>    
                    * print headers
                    Given url baseUrl
                    And path '<path>'
                    Then params <param>
                    When method {method.upper()}
                    Then status <statusCode>
                    And print response

                    Examples:
                    | read('../data/{csv_file_name}') |
                    
                """
    else:
        return f"""
                #{test_case.id}
                #{test_case.testcasename}
                {f'@{parent_tag} ' if parent_tag else ''} @{sub_tag} @{method.lower()} @{test_case.id}
                Scenario Outline: <testcaseno>    
                    * print headers
                    Given url baseUrl
                    And path '<path>'        
                    When method {method.upper()}
                    Then status <statusCode>
                    And print response


                    Examples:
                    | read('../data/{csv_file_name}') |
                    
                    
                """
                    # And match response.<field1> == "<value1>"


def move_testcase_data_to_remote(project_id):
    project_ins = Project.objects.get(id=int(project_id))
    client_name = project_ins.tenant.name
    parent_dir = os.path.dirname(BASE_DIR)
    src_java_folder = (
        f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java/"
    )
    try:
        remote_manager = RemoteFileManager()
        remote_manager.connect()
        data_directory = os.path.join(
            settings.WORKSPACE_PATH,
            get_project_folder_name(client_name, project_ins.title),
            "src/test/java/data/",
        )
        remote_manager.delete_all_files_in_remote_directory(
            data_directory, ["environmentDetails.json"]
        )

        payloads_directory = os.path.join(
            settings.WORKSPACE_PATH,
            get_project_folder_name(client_name, project_ins.title),
            "src/test/java/jsonPayloads/",
        )
        test_suite_folder = os.path.join(
            settings.WORKSPACE_PATH,
            get_project_folder_name(client_name, project_ins.title),
            "src/test/java/testSuit/",
        )
        # print(test_suite_folder,'test_suite_folder')
        remote_manager.create_remote_directory(test_suite_folder)

        remote_manager.delete_all_files_in_remote_directory(payloads_directory, [])

        local_directory = os.path.join(parent_dir, src_java_folder)
        if not os.path.exists(local_directory):
            os.mkdir(local_directory)
        remote_directory = os.path.join(
            settings.WORKSPACE_PATH,
            get_project_folder_name(client_name, project_ins.title),
            "src/test/java/",
        )
        remote_manager.move_directory_to_remote(local_directory, remote_directory)

    except Exception as e:
        print(e, "error")
        # print(f"Error: Maven command returned non-zero exit status {e.returncode}.")
        # print(f"Command output:\n{e.output}")
    finally:
        remote_manager.disconnect()


def move_testcase_data_to_local(project_id):
    project_ins = Project.objects.get(id=int(project_id))
    client_name = project_ins.tenant.name
    parent_dir = os.path.dirname(BASE_DIR)
    src_java_folder = (
        f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java/"
    )
    try:
        local_manager = LocalFileManager()
        src_directory = os.path.join(parent_dir, src_java_folder)
        if not os.path.exists(src_directory):
            os.mkdir(src_directory)
        dest_directory = os.path.join(
            settings.WORKSPACE_PATH,
            get_project_folder_name(client_name, project_ins.title),
            "src/test/java/",
        )
        local_manager.move_directory(src_directory, dest_directory)
        local_manager.delete_directory(src_directory)
    except Exception as e:
        print(e, "error")



#-----------------updating particular scenario-
def move_files_to_remote_sys(client_name, project_ins,local_directory,remote_manager):
    try:
        remote_directory = os.path.join(
            settings.WORKSPACE_PATH,
            get_project_folder_name(client_name, project_ins.title),
            "src/test/java/",
        )
        remote_manager.move_directory_to_remote(local_directory, remote_directory)

    except Exception as e:
        print(e, "error move_files_to_remote_sys")
    finally:
        remote_manager.disconnect()

def creat_updated_testcase_input(project_ins,test_case,folder_name,parent_tag):
    if test_case and test_case.additional_param:
        client_name = project_ins.tenant.name
        parent_dir = os.path.dirname(BASE_DIR)
        # Prepare paths
        src_feature_folder = os.path.join(
            parent_dir,
            f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java/testSuit",
        )
        src_payloads_folder = os.path.join(
            parent_dir,
            f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java/jsonPayloads",
        )
        src_data_folder = os.path.join(
            parent_dir,
            f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java/data",
        )
        os.makedirs(src_feature_folder, exist_ok=True)
        os.makedirs(src_payloads_folder, exist_ok=True)
        os.makedirs(src_data_folder, exist_ok=True)
        local_directory =  os.path.join(
            parent_dir,
            f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java",
        )
        
        test_inp_dict = _get_test_inputs(project_ins.id)

        # keys_list = ProjectHeader.objects.filter(project_id=int(project_ins.id)).values_list(
        #     "key", flat=True
        # )
        # headers_list = list(keys_list)
        # slug_headers = [replace_hyphen(header) for header in headers_list]
        # feature_header_variables = _generate_feature_header(slug_headers)

        # test_cases = TestCase.objects.filter(project=project_ins)
        # folder_names = list(
        #     test_cases.values_list(
        #         "tag__slug",
        #         "tag__parent__slug",
        #     ).distinct()
        # )

        # for sub_tag, parent_tag in folder_names:
        #     # feature_file_path = os.path.join(src_feature_folder, f"{method.capitalize()}.feature")
        remote_feature_folder = os.path.join(
            settings.WORKSPACE_PATH,
            get_project_folder_name(client_name, project_ins.title),
            "src/test/java/testSuit/",
        )
        feature_file_path = os.path.join(src_feature_folder, f"{folder_name}.feature")
        remote_file_path = os.path.join(remote_feature_folder, f"{folder_name}.feature")

        remote_manager = RemoteFileManager()
        remote_manager.connect()
        file_created = remote_manager.create_remote_file(remote_file_path)
        remote_manager.copy_file_to_local(remote_file_path,feature_file_path)
        if file_created:
            with open(feature_file_path, "w") as feature_file:
                feature_file.write(
            f"""@all {f'@{parent_tag} ' if parent_tag else ''} @{folder_name}
            Feature: {folder_name} API demo\n\n  
                Background:\n    
                * print baseUrl
                * configure headers = read('classpath:../configurations/header.js')
        
                        """
                    )
        generate_single_test_inputs(
            test_case,
            folder_name,
            parent_tag,
            test_inp_dict,
            test_case.method,
            src_payloads_folder,
            src_data_folder,
            feature_file_path,
        )
        move_files_to_remote_sys(client_name, project_ins,local_directory,remote_manager)
        local_manager = LocalFileManager()
        local_manager.delete_directory(local_directory)

        
def generate_single_test_inputs(
    test_case,
    sub_tag,
    parent_tag,
    test_inp_dict,
    method,
    src_payloads_folder,
    src_data_folder,
    feature_file_path,
    ):
    
    test_input = test_inp_dict.get(test_case.id, [])
    req_params = test_case.additional_param or {}
    headers = req_params.get("header", {})
    header_keys = list(headers.keys())

    # Process headers and request data
    headers_json = _process_headers(header_keys, headers)
    req_data = test_case.req_body
    req_data = _normalize_request_data(req_data)
    # testcasename = test_case.testcasename
    status_code=None
    if method.lower() == "get":
        params = req_params.get("params", {})
        csv_file_name = (
            f"{method.capitalize()}_csv_{test_case.testid}_{test_case.id}.csv"
        )
        csv_file_path = _write_get_csv_payload(
            test_case, req_params, headers_json, src_data_folder, csv_file_name,test_input
        )

        # Generate scenario for feature file
        scenario = generate_get_scenario(
            test_case, params, sub_tag, parent_tag, method, csv_file_name
        )

    else:
        # Generate file paths for payloads and data
        json_file_name = f"{method.capitalize()}_{test_case.testid}_{test_case.id}.json"
        json_file_path = _write_json_payload(
            req_data, src_payloads_folder, json_file_name
        )

        csv_file_name = (
            f"{method.capitalize()}_csv_{test_case.testid}_{test_case.id}.csv"
        )
        csv_file_path = _write_csv_payload(
            test_case,
            req_params,
            req_data,
            headers_json,
            src_data_folder,
            csv_file_name,
            status_code,
            test_input
        )

        # Generate scenario for feature file
        scenario = _generate_scenario(
            test_case,
            sub_tag,
            parent_tag,
            method,
            json_file_name,
            csv_file_name,
            req_params,
        )

    update_or_append_scenario(feature_file_path,test_case.id,scenario)


def read_file(file_path):
    """Read content from a file."""
    with open(file_path, 'r') as file:
        return file.read()

def write_file(file_path, content):
    """Write content to a file."""
    with open(file_path, 'w') as file:
        file.write(content)

def update_or_append_scenario(file_path, scenario_id, new_scenario):
    content = read_file(file_path)
    # print(content,'content',file_path)
    scenario_start = f"#{scenario_id}"
    if scenario_start in content:
        start_idx = content.index(scenario_start)
        end_idx = content.find("\n\n", start_idx)
        if end_idx == -1:
            end_idx = len(content)
        
        updated_content = content[:start_idx] + new_scenario + content[end_idx:]
        write_file(file_path, updated_content)
        print(f"Scenario #{scenario_id} updated.")
    else:
        # Append the new scenario at the end
        content += "\n\n" + new_scenario
        write_file(file_path, content)
        print(f"Scenario #{scenario_id} appended.")

def get_scenario_by_id(file_path, scenario_id):
    content = read_file(file_path)
    scenario_start = f"#{scenario_id}"
    if scenario_start in content:
        start_idx = content.index(scenario_start)
        end_idx = content.find("\n\n", start_idx)
        if end_idx == -1:
            end_idx = len(content)
        
        scenario = content[start_idx:end_idx].strip()
        return scenario
    else:
        print(f"Scenario #{scenario_id} not found.")
        return None



def prepare_testinput_data(test_case,test_input,writer):
    req_params = test_case.additional_param or {}
    headers = req_params.get("header", {})
    header_keys = list(headers.keys())

    # Process headers and request data
    headers_json = _process_headers(header_keys, headers)
    req_data = test_case.req_body
    req_data = _normalize_request_data(req_data)
    status_code = 200
    url = req_params.get("path", "")
    parsed_url = urlparse(url)
    if req_params.get("request_type", "") == "formdata" and len(req_params.get("request", {}).keys()) == 1:
        # Write the header for formdata type request
        writer.writerow(["testcaseno", "path", "fieldkey", "fieldvalue", "headers", "statusCode"])
    else:
        # Write the header for general requests
        if test_input:
            keys = get_keys(test_input[0].req_body) if test_input[0].req_body else []
            # keys = [
            #     key
            #     for key in test_input[0].req_body.keys()
            #     if test_input[0].req_body
            # ]
            header = ["testcaseno", "path"] + list(keys) + ["headers", "statusCode"]
        else:
            all_keys = get_keys(req_data)
            header = ["testcaseno", "path"] + list(all_keys) + ["headers", "statusCode"]
        writer.writerow(header)

    # Handle writing for formdata request type
    if req_params.get("request_type", "") == "formdata" and len(req_params.get("request", {}).keys()) == 1:
        req_dt = list(req_data.items())[0]
        if test_case.additional_param:
            row = [
                test_case.testcasename, 
                parsed_url.path
            ] + list(req_dt) + list(headers_json) + [test_case.additional_param.get("status_code",status_code) if test_case.additional_param else None]
        writer.writerow(row)
        if test_input:
            for entry in test_input:
                # Assuming entry.req_body is a dictionary
                if entry.req_body:
                    row = [
                        entry.title,
                        parsed_url.path
                    ] + [entry.req_body.get(key) for key in all_keys if key in entry.req_body] + [headers_json, entry.additional_param.get("status_code",status_code) if entry.additional_param else None]
                    writer.writerow(row)
    else:
        # Handle writing for non-formdata requests
        all_keys = get_keys(req_data)
        if test_case.additional_param:
            row = [
                test_case.testcasename,
                parsed_url.path
            ] + get_key_values(req_data,all_keys) + [headers_json, test_case.additional_param.get("status_code",status_code) if test_case.additional_param else None]
            writer.writerow(row)
        if test_input:
            for entry in test_input:
                # Assuming entry.req_body is a dictionary
                if entry.req_body:
                    row = [
                        entry.title,
                        parsed_url.path
                    ] + [entry.req_body.get(key) for key in all_keys if key in entry.req_body] + [headers_json, entry.additional_param.get("status_code",status_code) if entry.additional_param else None]
                    writer.writerow(row)
    return writer



import io
from django.core.files.storage import FileSystemStorage

def create_nested_json(headers, row):
    result = {}
    for i in range(len(headers)):
        keys = headers[i].split(".")  # Split header by dot notation
        current_level = result
        for key in keys[:-1]:  # Traverse or create nested dictionaries
            if key not in current_level:
                current_level[key] = {}
            current_level = current_level[key]
        try:
            current_level[keys[-1]] = row[i]  # Assign the value to the last key
        except:
            pass
    return result

def upload_testcase_inputs(csv_file,project_ins,test_case):
    client_name = project_ins.tenant.name
    testcase_method = (test_case.method or "Post").title()
    req_param = test_case.additional_param if test_case.additional_param else {}
    # req_body = test_case.req_body
    payload_format = prepare_data_format(test_case.req_body) if test_case.req_body else {}
    io_string = io.StringIO(csv_file)
    reader = csv.DictReader(io_string)

    remote_file_folder = os.path.join(
        settings.WORKSPACE_PATH,
        get_project_folder_name(client_name, project_ins.title),
        "src/test/java/data/"
    )

    data_file_name = f"{testcase_method}_csv_{test_case.testid}_{test_case.id}.csv"
    remote_file_path = os.path.join(remote_file_folder, data_file_name)

    parent_dir = os.path.dirname(BASE_DIR)
    src_data_folder = f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java/data"
    base_directory = os.path.join(parent_dir, src_data_folder)

    # Make sure the base directory exists
    os.makedirs(base_directory, exist_ok=True)

    file_path = os.path.join(base_directory, data_file_name)

    if os.path.exists(file_path):
        os.remove(file_path)
    
    import_file_bytes = csv_file.encode('utf-8')  # Convert the string to bytes

    # Create a BytesIO object
    file_like_object = io.BytesIO(import_file_bytes)
    fs = FileSystemStorage(location=base_directory)
    filename = fs.save(os.path.basename(file_path), file_like_object)

    remote_manager = RemoteFileManager()
    remote_manager.connect()
    remote_manager.copy_file_to_remote(file_path, remote_file_path)
    remote_manager.disconnect()
  
    # file_url = fs.url(filename)

    input_data = [row for row in reader]
    # Clear previous input values
    TestCaseInput.objects.filter(testcase=test_case).delete()

    if test_case.tool_type != "ai":
        if req_param.get("request_type", "") == "formdata" and len(req_param.get("request", {}).keys()) == 1:
            for row in input_data:
                title = row['testcaseno'] 
                path = row['path']
                headers = row['headers']
                json_obj = {row["fieldkey"]: row["fieldvalue"]}
                add_params = {
                    'path': path,
                    "header":headers,
                    "status_code": row.get('statusCode'),
                    "request":json_obj
                }
                TestCaseInput.objects.create(testcase=test_case,req_body =json_obj, additional_param=add_params)
        else:
            for row in input_data:
                title = row['testcaseno'] 
                headers = row['headers']
                path = row['path']
                dynamic_fields = {key: row[key] for key in row if key not in ['testcaseno', 'path', 'headers', 'statusCode']}
                req_data = replace_payload_vals(payload_format, dynamic_fields)
                
                add_params = {
                    'path': path,
                    "header":headers,
                    "status_code": row.get('statusCode'),
                    "request":req_data
                }
                TestCaseInput.objects.create(testcase=test_case,title=title,req_body = req_data, additional_param=add_params)
    else:
        for row in input_data:
            title = row['testcaseno'] 
            path = row['path']
            headers = row['headers']
            
            dynamic_fields = {key: row[key] for key in row if key not in ['testcaseno', 'path', 'headers', 'statusCode']}
            req_data = replace_payload_vals(payload_format, dynamic_fields)
            # print(req_data,'req_data')
            add_params = {
                'path': path,
                "header":headers,
                "status_code": row.get('statusCode'),
                "request":req_data
            }
            obj = TestCaseInput.objects.filter(testcase=test_case, title=title).first()
            if obj:
                obj.additional_param = add_params
                obj.req_body = req_data
                obj.save()
            elif title:
                TestCaseInput.objects.create(
                    testcase=test_case, title=title,req_body = dynamic_fields, additional_param=add_params
                )



def copy_remote_files_to_local(project_ins,feature_name):
    client_name = project_ins.tenant.name
    parent_dir = os.path.dirname(BASE_DIR)
    # Prepare paths
    src_feature_folder = os.path.join(
        parent_dir,
        f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java/testSuit",
    )
    src_payloads_folder = os.path.join(
        parent_dir,
        f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java/jsonPayloads",
    )
    src_data_folder = os.path.join(
        parent_dir,
        f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java/data",
    )
    os.makedirs(src_feature_folder, exist_ok=True)
    os.makedirs(src_payloads_folder, exist_ok=True)
    os.makedirs(src_data_folder, exist_ok=True)
    local_directory =  os.path.join(
        parent_dir,
        f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java",
    )
    
    remote_feature_folder = os.path.join(
        settings.WORKSPACE_PATH,
        get_project_folder_name(client_name, project_ins.title),
        "src/test/java/testSuit/",
    )
    feature_file_path = os.path.join(src_feature_folder, f"{feature_name}.feature")
    remote_file_path = os.path.join(remote_feature_folder, f"{feature_name}.feature")

    remote_manager = RemoteFileManager()
    remote_manager.connect()
    file_created = remote_manager.create_remote_file(remote_file_path)
    remote_manager.copy_file_to_local(remote_file_path,feature_file_path)

    return feature_file_path


def get_testscript_by_id(file_path, scenario_id):
    target_id = f"#{scenario_id}"
    capture = False
    lines_to_skip = 2
    content = []

    with open(file_path, 'r', encoding='utf-8') as file:
        for line in file:
            stripped = line.strip()

            if stripped.startswith('#') and stripped[1:].isdigit():
                if stripped == target_id:
                    capture = True
                    lines_to_skip = 2
                    continue
                elif capture:
                    break  # End of the current scenario

            if capture:
                if lines_to_skip > 0:
                    lines_to_skip -= 1  # Skip internal headers
                else:
                    content.append(line)  # Preserve full formatting (including indentation)

    return ''.join(content).rstrip() if content else None



def updated_generated_data_into_remote_files(test_case,test_input):

    project_ins = test_case.project
    client_name = project_ins.tenant.name
    parent_dir = os.path.dirname(BASE_DIR)

    # # Prepare paths
    # src_feature_folder = os.path.join(
    #     parent_dir,
    #     f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java/testSuit",
    # )
    # src_payloads_folder = os.path.join(
    #     parent_dir,
    #     f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java/jsonPayloads",
    # )
    src_data_folder = os.path.join(
        parent_dir,
        f"quix_workspace/{get_project_folder_name(client_name, project_ins.title)}_src_data/java/data",
    )
    # os.makedirs(src_feature_folder, exist_ok=True)
    # os.makedirs(src_payloads_folder, exist_ok=True)
    os.makedirs(src_data_folder, exist_ok=True)

    method = test_case.method
    req_params = test_case.additional_param or {}
    headers = req_params.get("header", {})
    header_keys = list(headers.keys())

    # Process headers and request data
    headers_json = _process_headers(header_keys, headers)
    req_data = test_case.req_body
    req_data = _normalize_request_data(req_data)
    # testcasename = test_case.testcasename
    status_code=None
    csv_file_name = (
        f"{method.capitalize()}_csv_{test_case.testid}_{test_case.id}.csv"
    )
    # print(method,'method-====')
    if method.lower() == "get":
        # params = req_params.get("params", {})
        csv_file_path = _write_get_csv_payload(
            test_case, req_params, headers_json, src_data_folder, csv_file_name,test_input
        )
        # print(csv_file_path,'csv_file_path')

    else:
        csv_file_path = _write_csv_payload(
            test_case,
            req_params,
            req_data,
            headers_json,
            src_data_folder,
            csv_file_name,
            status_code,
            test_input
        )

    remote_file_folder = os.path.join(
        settings.WORKSPACE_PATH,
        get_project_folder_name(client_name, project_ins.title),
        "src/test/java/data/"
    )

    # data_file_name = f"{method}_csv_{test_case.testid}_{test_case.id}.csv"
    remote_file_path = os.path.join(remote_file_folder, csv_file_name)

    remote_manager = RemoteFileManager()
    remote_manager.connect()
    remote_manager.copy_file_to_remote(csv_file_path, remote_file_path)
    remote_manager.disconnect()