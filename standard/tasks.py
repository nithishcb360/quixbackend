import base64
import csv
import json
import logging
from datetime import datetime, timedelta

from celery import shared_task
from celery.exceptions import MaxRetriesExceededError
from django.utils import timezone
from requests.exceptions import HTTPError
from botocore.exceptions import ClientError, NoCredentialsError
from slugify import slugify

from master.models import Tag
from notification.models import Notification
from quix_automation_api import settings
from testapp.models import ExecutionTagReport, Project, TestCase, TestCaseEnv, TestCaseExecution, TestCaseInput
from utils.env_manager import EnvironmentDetailsManager
from utils.karate_report import upload_reports_to_s3
from celery.exceptions import MaxRetriesExceededError
from utils.karate_utils import creat_updated_testcase_input, updated_generated_data_into_remote_files, upload_testcase_inputs
from utils.maven_runner import MavenTestRunner
from utils.maven_utils import (MavenProjectLocalManager,
                               MavenProjectRemoteManager)
from utils.notification_utils import create_notification
from utils.persist_postman import (persist_imported_testcases,
                                   persist_parsed_data)
from utils.postman_extract import PostmanProcessor
from utils.swagger_extract import SwaggerProcessor

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=5, default_retry_delay=30)
def mvn_project_creation_job(self, tenant_name, proj_name, user_id):
    try:
        if settings.CONNECT_TO_REMOTE:
            mvn_proj = MavenProjectRemoteManager()
            mvn_proj.generate_maven_project_on_remote(
                tenant_name, proj_name
            )
        else:
            mvn_proj = MavenProjectLocalManager()
            mvn_proj.generate_maven_project_on_local(
                tenant_name, proj_name
            )
        
        create_notification(
            user_id=user_id,
            message=f"{proj_name} Project created successfully",
            title="Project created successfully",
            type="success",
        )
        return f"{tenant_name} - {proj_name} Project created successfully"
    except Exception as exc:
        try:
            # Retry if there is an error
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            # Handle failure after max retries
            create_notification(
                user_id=user_id,
                message=f"{proj_name} Project creation failed",
                title="Project creation failed",
                type="error",
            )
            print(f"Task {self.request.id} failed after max retries: {exc}")


@shared_task(bind=True, max_retries=5, default_retry_delay=30)
def update_env_config_job(self, env_id, user_id, is_create=False):
    try:
        instance = TestCaseEnv.objects.get(id=env_id)
        test_env_file = EnvironmentDetailsManager(instance.project_id, instance)
        test_env_file.save_env_details()

        if is_create:
            action = 'created'
        else:
            action = 'updated'

        create_notification(
            user_id=user_id,
            message=f"{instance.title} Environment config {action} successfully",
            title=f"Environment config {action} successfully",
            type="success",
        )
        
        return f"{instance.slug} Environment config updated successfully"
    except Exception as exc:
        try:
            # Retry if there is an error
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            if is_create:
                action = 'creation'
            else:
                action = 'updation'

            create_notification(
            user_id=user_id,
            message=f"{instance.slug} Environment config {action} Failed",
            title=f"Environment config {action} failed",
            type="error",
            )
            # Handle failure after max retries
            print(f"Task {self.request.id} failed after max retries: {exc}")


@shared_task(bind=True, max_retries=5, default_retry_delay=30)
def creat_updated_testcase_input_job(self, test_id, user_id):
    try:
        instance = TestCase.objects.get(id=test_id)
        parent_tag = None
        if instance.tag:
            parent_tag = instance.tag.parent.slug if instance.tag.parent else None
        tag = instance.tag.slug if instance.tag else "General"
        creat_updated_testcase_input(instance.project, instance, tag, parent_tag)

        # create notification
        create_notification(
            user_id=user_id,
            message=f"{tag} Test Scenarios updated successfully",
            title="Test Scenarios updated successfully",
            type="success",
        )
        return f"{tag} Test Scenarios updated successfully"
    except Exception as exc:
        print("error in testcase update", exc)
        logger.exception("Error while executing testcases.")
        try:
            # Retry if there is an error
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            create_notification(
            user_id=user_id,
            message=f"{tag} Test Scenarios updation failed",
            title="Test Scenarios updation failed",
            type="error",
            )
            # Handle failure after max retries
            print(f"Task {self.request.id} failed after max retries: {exc}")


@shared_task(bind=True, max_retries=5, default_retry_delay=30)
def run_automation_job(self, execute_id, mvn_tags, is_auth_req, user_id,testcase_id):
    instance = TestCaseExecution.objects.get(id=execute_id)
    try:
        maven_runner = MavenTestRunner(
            instance.env_id.project_id, instance.env_id, mvn_tags, is_auth_req
        )
        maven_runner.run_automation()
        report_url = None
        report_url, report_json,module_reports = upload_reports_to_s3(
            instance.testrun_id,
            instance.env_id.project_id.tenant,
            instance.env_id.project_id,
            instance.env_id,
        )
        # print(module_reports,'module_reports')
        instance.end_date = datetime.now()
        instance.result = report_json
        instance.report_url = report_url
        
        total_test_count = 0
        total_failed = 0
        tag_qs = Tag.objects.filter(project_id=instance.env_id.project_id.id)


        if instance.tags and instance.tags.all():
            tag_qs = instance.tags.all()

        tag_ins_dict = {tag.slug:tag for tag in tag_qs}
        testcase_input_qs = TestCaseInput.objects.filter(testcase_id=testcase_id)
        test_inpt_dict = {slugify(inpt.title):inpt for inpt in testcase_input_qs}
        print(module_reports,"module_reports")
        ex_reports = ExecutionTagReport.objects.filter(execution_id=instance)
        ex_reports_dct = {ex_rpt.tag.slug:ex_rpt for ex_rpt in ex_reports}

        for tag_slug, report_dt in module_reports.items():
            tag_obj = tag_ins_dict.get(tag_slug)
            total_count =report_dt.get("result",{}).get("total_count",0)
           
            scenario_content = report_dt.get("scenario_content",[])
            # print(scenario_content,'scenario_content')
            for scenario_res in scenario_content:
                result = {
                    "report_url":report_dt.get("report_url"),
                    "status":scenario_res.get("status")
                }
                # print(slugify(scenario_res.get("name","")),"input_slug")
                test_input = test_inpt_dict.get(slugify(scenario_res.get("name",""))) if scenario_res.get("name") else None
                if test_input:
                    # print(slugify(scenario_res.get("name","")),"found inputslug",test_input.id)
                    test_input.test_status = scenario_res.get("status")
                    test_input.result = result
                    test_input.save()

            if tag_obj and report_dt.get("report_url"):
                total_test_count += total_count
                total_failed += report_dt.get("result",{}).get("failed_count",0)

                if ex_reports_dct.get(tag_slug):
                    ex_tag_report = ex_reports_dct.get(tag_slug)
                    ex_tag_report.test_count = total_count
                    ex_tag_report.report_url = report_dt.get("report_url")
                    ex_tag_report.result = report_dt.get("result")
                    ex_tag_report.save()
                else:
                    ExecutionTagReport.objects.create(execution_id=instance,tag=tag_obj,test_count=total_count,report_url=report_dt.get("report_url"),result=report_dt.get("result"))
              
        instance.total_test_count = total_test_count
        instance.total_failed = total_failed
        instance.status ="Failed" if total_failed >0 else "Passed"
        instance.save()
        # create notification
        create_notification(
            user_id=user_id,
            message=f"Running karate tests and uploading reports for Execution is successful for {instance.project.title} project",
            title="Running karate tests and uploading reports for Execution successfully",
            type="success",
        )
        return f"Running karate tests and uploading reports for Execution {execute_id}."
    except Exception as exc:
        print("error", exc)
        instance.end_date = timezone.now()
        instance.status = "Failed"
        instance.errors = {"status": "failed", "error": str(exc)}
        instance.save()
        logger.exception("Error while executing testcases.")

        if _is_permanent_error(exc):
            create_notification(
                user_id=user_id,
                message=f"Running karate tests and uploading reports for Execution {execute_id} failed: {exc}",
                title="Running karate tests and uploading reports for Execution failed",
                type="error",
            )
            logger.warning(f"Task {self.request.id} permanent error, not retrying: {exc}")
            return f"Permanent error for Execution {execute_id}: {exc}"

        try:
            # Retry if there is an error
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            # create notification
            create_notification(
                user_id=user_id,
                message=f"Running karate tests and uploading reports for Execution {execute_id} failed.",
                title="Running karate tests and uploading reports for Execution failed",
                type="error",
            )
            # Handle failure after max retries
            print(f"Task {self.request.id} failed after max retries: {exc}")
            return f"Error whilr Running karate tests and uploading reports for Execution {execute_id}."


def _is_permanent_error(exc):
    """Return True for errors that won't be fixed by retrying."""
    if isinstance(exc, NoCredentialsError):
        return True
    if isinstance(exc, ClientError):
        code = exc.response.get("Error", {}).get("Code")
        status_code = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        if code in ("AccessDenied", "NoSuchBucket", "InvalidAccessKeyId", "SignatureDoesNotMatch"):
            return True
        if status_code in (401, 403, 404):
            return True
    if isinstance(exc, HTTPError):
        resp = getattr(exc, "response", None)
        if resp is not None and resp.status_code in (401, 403, 404):
            return True
    return False


@shared_task(bind=True, max_retries=5, default_retry_delay=30)
def process_swagger_job(self, swagger_url, project_id, project_title, user_id):
    try:
        processor = SwaggerProcessor(swagger_url)
        result = processor.process()
        rec_counts = persist_parsed_data(result, "swagger", swagger_url, project_id, [])

        # create notification
        create_notification(
            user_id=user_id,
            message=f"Swagger Processed successfully for {project_title} project.",
            title="Swagger Processed successfully.",
            type="success",
        )
        return f"Swagger Processed successfully."
    except Exception as exc:
        try:
            # Retry if there is an error
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            # create notification
            create_notification(
                user_id=user_id,
                message=f"Error while Processesing Swagger.",
                title="Swagger Processing failed.",
                type="error",
            )
            # Handle failure after max retries
            print(f"Task {self.request.id} failed after max retries: {exc}")
            return f"Error while Processesing Swagger."


@shared_task(bind=True, max_retries=5, default_retry_delay=30)
def process_postman_job(
    self, bs64_postman_file, bs64_env_file, postman_file_name, project_id, user_id
):
    try:
        postman_file = base64.b64decode(bs64_postman_file).decode('utf-8')
        env_file = base64.b64decode(bs64_env_file).decode('utf-8') if bs64_env_file else None
        processor = PostmanProcessor(
            postman_url=None, postman_file=postman_file, env_file=env_file
        )
        result, env_keys = processor.process_collections()
        counts = persist_parsed_data(
            result, "postman", postman_file_name, project_id, env_keys
        )
        # create notification
        create_notification(
            user_id=user_id,
            message=f"Postman collection Processing successfully.",
            title="Postman collection Processing successfully.",
            type="success",
        )

        return f"Postman collection Processed successfully."
    except Exception as exc:
        print("error", exc)
        logger.exception("Error while processing postman.")

        try:
            # Retry if there is an error
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            # create notification
            create_notification(
                user_id=user_id,
                message=f"Error while Processesing Postman.",
                title="Postman collection Processesing failed.",
                type="error",
            )
            # Handle failure after max retries
            print(f"Task {self.request.id} failed after max retries: {exc}")
            return f"Error while Processesing Postman."


@shared_task(bind=True, max_retries=5, default_retry_delay=30)
def process_importcsv_tests_job(self, data, file_name, project_id, user_id):
    try:
        persist_imported_testcases(data, "imported", file_name, project_id)
        # create notification
        create_notification(
            user_id=user_id,
            message=f"Testcase CSV file Processed successfully.",
            title="Testcase CSV file Processed successfully.",
            type="success",
        )
        return f"Testcase CSV file Processed successfully."
    except Exception as exc:
        try:
            # Retry if there is an error
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            # create notification
            create_notification(
                user_id=user_id,
                message=f"Error while Processesing Testcase CSV file.",
                title="Error while Processesing Testcase CSV file.",
                type="error",
            )
            # Handle failure after max retries
            print(f"Task {self.request.id} failed after max retries: {exc}")
            return f"Error while Processesing Testcase CSV file."



@shared_task(bind=True, max_retries=5, default_retry_delay=30)
def process_testcase_addinputs(self,bs64_file, test_id, project_id, user_id):
    try:
        project = Project.objects.get(id=project_id)
        testcase = TestCase.objects.get(id=test_id)
        import_file = base64.b64decode(bs64_file).decode('utf-8')
        upload_testcase_inputs(import_file,project,testcase)

        # create notification
        create_notification(
            user_id=user_id,
            message=f"Testcase Inputs added successfully for {testcase.testcasename}.",
            title="Testcase Inputs added successfully.",
            type="success",
        )
        return f"Testcase Inputs added successfully."
    except Exception as exc:
        print("error", exc)
        logger.exception("Error while adding Testcase Inputs.")

        try:
            # Retry if there is an error
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            # create notification
            create_notification(
                user_id=user_id,
                message=f"Testcase Inputs adding failed.",
                title="Testcase Inputs adding failed.",
                type="error",
            )
            # Handle failure after max retries
            print(f"Task {self.request.id} failed after max retries: {exc}")
            return f"Error while adding Testcase Inputs."



@shared_task(bind=True, max_retries=5, default_retry_delay=30)
def process_generated_tests(self,test_id, user_id):
    try:
        # project = Project.objects.get(id=project_id)
        test_case = TestCase.objects.get(id=test_id)
        test_inputs = TestCaseInput.objects.filter(testcase=test_case)
        updated_generated_data_into_remote_files(test_case,test_inputs)

        # create notification
        create_notification(
            user_id=user_id,
            message=f"Generated testcase CSV data added successfully for {test_case.testcasename}.",
            title="Generated testcase CSV data added successfully.",
            type="success",
        )
        return f"Generated testcase CSV data added successfully."
    except Exception as exc:
        print("error", exc)
        logger.exception("Error while adding generated testcase CSV data.")

        try:
            # Retry if there is an error
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            # create notification
            create_notification(
                user_id=user_id,
                message=f"Testcase CSV data adding failed.",
                title="Testcase CSV data adding failed.",
                type="error",
            )
            # Handle failure after max retries
            print(f"Task {self.request.id} failed after max retries: {exc}")
            return f"Error while adding Testcase CSV data."


@shared_task
def cleanup_stuck_executions(max_age_minutes=60):
    """Mark TestCaseExecution rows stuck in 'In Progress' beyond max_age_minutes as Failed."""
    cutoff = timezone.now() - timedelta(minutes=max_age_minutes)
    stuck = TestCaseExecution.objects.filter(status="In Progress", start_date__lt=cutoff)
    count = stuck.count()
    if count:
        stuck.update(
            status="Failed",
            end_date=timezone.now(),
            errors={"status": "failed", "error": f"Abandoned: exceeded {max_age_minutes} minute watchdog."},
        )
        logger.warning(f"cleanup_stuck_executions marked {count} runs as Failed.")
    return f"Marked {count} stuck executions as Failed."
