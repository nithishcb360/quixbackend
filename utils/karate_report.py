import json
import os
import shutil
import re

import requests
import boto3
from slugify import slugify
from django.urls import reverse
from botocore.exceptions import NoCredentialsError
from django.conf import settings
from quix_automation_api.settings import BASE_DIR

from utils.common_utils import get_project_folder_name
from utils.file_manager import RemoteFileManager


def generate_presigned_url(client,file_key):
    # Generate presigned URL with query parameters
    url = client.generate_presigned_url(ClientMethod='get_object',
                                        Params={
                                            'Bucket':  settings.AWS_STORAGE_BUCKET_NAME,
                                            'Key': file_key,
                                            # 'ResponseContentType': 'text/plain',
                                        },
                                        ExpiresIn=settings.REPORT_EXPIRES_IN_SEC)
    return url

def get_s3_client():
    """Returns an S3 client with proper credentials."""
    client_kwargs = {
        "aws_access_key_id": settings.AWS_ACCESS_KEY_ID,
        "aws_secret_access_key": settings.AWS_SECRET_ACCESS_KEY,
    }
    if settings.DIGITALOCEAN_SPACES_ENDPOINT:
        client_kwargs["endpoint_url"] = settings.DIGITALOCEAN_SPACES_ENDPOINT
    if settings.AWS_S3_REGION_NAME:
        client_kwargs["region_name"] = settings.AWS_S3_REGION_NAME
    return boto3.client("s3", **client_kwargs)


def replace_urls_in_content(s3_client,content, head_base_url, body_base_url,s3_folder_path):
    """Replace all relative URLs in head and body content."""
    head_pattern = r"(<head.*?>.*?</head>)"
    body_pattern = r"(<body.*?>.*?</body>)"
    static_base = head_base_url
    if settings.KARATE_STATIC_ROOT:
        static_base = settings.KARATE_STATIC_ROOT
    def replace_in_head(match):
        head_content = match.group(1)
        return re.sub(
            r'(href|src)="(res/[^"]+)"',
            lambda m: f'{m.group(1)}="{static_base}/{m.group(2)}"',
            head_content,
        )

    def replace_in_body(match):
        body_content = match.group(1)
        return re.sub(
            r'(href|src)="([^"]+)"',
            lambda m: handle_body_replacement(s3_client,m, s3_folder_path),
            body_content,
        )

    content = re.sub(head_pattern, replace_in_head, content, flags=re.DOTALL)
    return re.sub(body_pattern, replace_in_body, content, flags=re.DOTALL)


def handle_body_replacement(s3_client,match, s3_folder_path):
    """Handle replacing URLs inside the body content."""
    attr, url = match.groups()
    file_url = f"{s3_folder_path}/{url}"
    # Modify logic for specific URLs
    if url == "https://karatelabs.io":
        return f'{attr}="#"'
    elif url == "karate-labs-logo-ring.svg":
        return f'{attr}="#" target="_blank" alt="{settings.SYSTEM_NAME}"'
    # print(file_url,'file_url')
    # Handle relative URLs
    if not url.startswith(("http://", "https://", "//", "#")):
        # report_fl_url = reverse("summary_view", args=[tesst_ex_obj.pk, url])
        signed_url = generate_presigned_url(s3_client,file_url)
        # base_url = f"{settings.HOST_URL}{url}"
        return f'{attr}="{signed_url}" target="_blank"'

    return match.group(0)


def upload_report_file(s3_client, local_path, s3_path, content_type, bucket_name):
    """Upload a single file to S3."""
    try:
        s3_client.upload_file(
            local_path,
            bucket_name,
            s3_path,
            ExtraArgs={"ContentType": content_type},
        )
    except FileNotFoundError:
        print(f"File {local_path} not found")
    except NoCredentialsError:
        print("Credentials not available")
    except Exception as e:
        print("unable to upload report,", e)
    
    print("Reports uploaded successfully.")
    

def process_local_html_files(
    local_folder_path, s3_folder_path, cloudfront_url, s3_client, bucket_name
):
    """Process and upload HTML files to S3 after replacing URLs."""
    for root, dirs, files in os.walk(local_folder_path):
        for file in files:
            if file.endswith(".html"):
                html_file_path = os.path.join(root, file)
                with open(html_file_path, "r") as file_content:
                    content = file_content.read()

                # Replace URLs in the content
                content = replace_urls_in_content(
                   s3_client, content, cloudfront_url, f"{cloudfront_url}/{s3_folder_path}",s3_folder_path
                )

                # Write modified content back to the file
                with open(html_file_path, "w") as file_content:
                    file_content.write(content)

            # Upload file to S3
            local_path = os.path.join(root, file)
            relative_path = os.path.relpath(local_path, local_folder_path)
            s3_path = os.path.join(s3_folder_path, relative_path).replace("\\", "/")
            content_type = "text/html" if file.endswith(".html") else "text/plain"

            upload_report_file(
                s3_client, local_path, s3_path, content_type, bucket_name
            )
    # print("done uploading====")

from bs4 import BeautifulSoup

def extract_scenarios_from_url(url):
    response = requests.get(url)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    scenarios = []

    for heading in soup.select("div.scenario-heading"):
        scenario_id = heading.get("id", "").strip()
        name_tag = heading.select_one(".scenario-name")
        name = name_tag.text.strip() if name_tag else ""
        testcase_parts = name.rsplit("-",1) if name else []
        testcase_path = testcase_parts[0] if testcase_parts else None
        testcase_name = testcase_parts[1] if len(testcase_parts) > 1 else None
        if not testcase_name and testcase_path:
            testcase_name = testcase_path
            testcase_path = ""
        print(name,'testcase_path,testcase_name',testcase_path,testcase_name)
        # Check for failed class in the time row
        status_div = heading.find("div", class_="scenario-time")
        # print(status_div,'status_div',)
        status = "failed" if status_div and "failed" in status_div.get("class", []) else "passed"

        # Now try to find the step containing the API path
        # We'll find the parent .scenario div and then look for .step-cell containing "path"
        scenario_div = heading.find_parent("div", class_="scenario")
        path = None

        if scenario_div:
            step_cells = scenario_div.select("div.step-cell")
            for cell in step_cells:
                span = cell.find("span")
                if span and "path" in span.text:
                    path = span.text.strip().replace("path", "").strip()
                    break

        scenarios.append({
            "id": scenario_id,
            "path_name": name,
            "path": testcase_path,
            "name": testcase_name,
            "status": status,
            "api_path": path
        })

    return scenarios

def prepare_module_reports(s3_client,s3_folder_path, directory):
    html_files = []
    # json_files = []

    for filename in os.listdir(directory):
        if filename.startswith("testSuit") and (filename.endswith(".html") or filename.endswith(".karate-json.txt")):
            html_files.append(filename)
        # elif filename.startswith("testSuit") and filename.endswith(".json"):
        #     json_files.append(filename)
    module_reports = {}
    for module in html_files:
        if module.endswith(".karate-json.txt"):
            signed_url = generate_presigned_url(s3_client,file_key=f"{s3_folder_path}/{module}")
            # print(signed_url,'signed_url',module)
            module_data = {
                "report_url":signed_url,
                "scenario_content":[],
                "result":{}
            }
            # url_request = requests.get(signed_url)
            # if url_request.status_code == 200:
            #     file_json = json.loads(url_request.text)
            filename = module.replace(".karate-json.txt",".html")
            html_signed_url = generate_presigned_url(s3_client,file_key=f"{s3_folder_path}/{filename}")
            scenario_content = extract_scenarios_from_url(html_signed_url)
            # print(scenario_content,'scenario_content')
            file_path = os.path.join(directory, module)
            try:
                with open(file_path, 'r') as f:
                    json_data = json.load(f)
                passed_count = int(json_data.get("passedCount",0))
                failed_count = int(json_data.get("failedCount",0))
                total_count =  failed_count + passed_count
                test_status = "failed" if failed_count >= 1 else "passed"

                module_data.update({
                    "report_url":html_signed_url,
                    "scenario_content":scenario_content,
                    "result":{"status":test_status,"failed_count":failed_count,"passed_count":passed_count,"total_count":total_count}
                })
            except json.JSONDecodeError:
                print(f"Invalid JSON in: {module}")
            except Exception as e:
                print(f"Error reading {module}: {e}")
                
            tag_slug = module
            match = re.search(r"testSuit\.(.*?)(?:\.html|\.karate-json\.txt)$", module)
            if match:
                tag_slug = match.group(1)
            module_reports.update({tag_slug:module_data})

    return module_reports

def upload_reports_to_s3(testrun_id, client, project_ins, test_env):
    s3_folder_path = f"{client.slug}/{project_ins.slug}/{test_env.slug}/{testrun_id}"
    proj_path = os.path.join(
        settings.WORKSPACE_PATH,
        get_project_folder_name(client.name, project_ins.title),
    )

    remote_karate_report_path = os.path.join(proj_path, "target/karate-reports")
    parent_dir = os.path.dirname(BASE_DIR)
    karate_report_folder = (
        f"{get_project_folder_name(client.name, project_ins.title)}_karate_report/"
    )
    local_folder_path = os.path.join(parent_dir, f"quix_workspace/{karate_report_folder}")
    # local_folder_path = "/home/mallikarjun02/eclipse-workspace/karate/target/karate-reports/"

    # Connect to remote and copy reports to local folder
    remote_manager = RemoteFileManager()
    remote_manager.connect()
    remote_manager.copy_folder_to_local(remote_karate_report_path, local_folder_path)
    remote_manager.disconnect()

    # Set up cloudfront URL and S3 client
    cloudfront_url = settings.CLOUDFRONT_URL
    s3_client = get_s3_client()
    bucket_name = settings.AWS_STORAGE_BUCKET_NAME

    # Process local HTML files and upload them to S3
    process_local_html_files(
        local_folder_path, s3_folder_path, cloudfront_url, s3_client, bucket_name
    )

    rep_url = generate_presigned_url(s3_client,file_key=f"{s3_folder_path}/karate-summary.html")
    # print(rep_url,'rep_url')
    # # Construct the final CloudFront URL for the report
    # cf_url = f"{cloudfront_url}/{s3_folder_path}/karate-summary.html"
    # print(cf_url, "report url")
    
    file_json = {}
    if rep_url:
        # file_url = rep_url.replace(".html", "-json.txt")
        file_key=f"{s3_folder_path}/karate-summary-json.txt"
        signed_url = generate_presigned_url(s3_client, file_key)
        url_request = requests.get(signed_url)
        # print(url_request.status_code,'status code')
        if url_request.status_code == 200:
            file_json = json.loads(url_request.text)
    module_reports = prepare_module_reports(s3_client,s3_folder_path, local_folder_path)
    # Delete local report folder after uploading
    try:
        if os.path.exists(local_folder_path):
            shutil.rmtree(local_folder_path)
            print(f"Deleted folder and its contents: {local_folder_path}")
        else:
            print(f"Folder does not exist: {local_folder_path}")
    except Exception as e:
        print(f"Error deleting folder {local_folder_path}: {str(e)}")

    return rep_url,file_json, module_reports
