import csv
import io
import json
import time
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser
from standard.tasks import process_importcsv_tests_job, process_postman_job, process_swagger_job, process_testcase_addinputs
from testapp.models import Project, TestCase, TestCaseInput
from testapp.serializers import CSVSerializer, PostmanSerializer, SwaggerSerializer
from utils.common_utils import get_delay_based_on_size
from utils.custom_messages import ErrorMessage
from utils.decorators import check_permission, exception_handler
from utils.karate_utils import prepare_testinput_data, upload_testcase_inputs
from utils.core_api import BaseAPIView
from drf_yasg.utils import swagger_auto_schema
import base64
from django.http import HttpResponse


class ImportPostmanView(BaseAPIView):
    parser_classes = [MultiPartParser, FormParser]

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="Imports test cases from postman collection file",
        request_body=PostmanSerializer,
        responses={200: """{
            "status": "success",
            "message": "File processed successfully."
        }""", 500: "Unknown error occurred"},
    )
    @check_permission("testapp.import postman")
    @exception_handler()
    def post(self, request, *args, **kwargs):
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)

        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(errors={"project_id": ["Project does not exist."]}, message= ErrorMessage.PROJECT_DOESNOT_EXIST,
            status=status.HTTP_400_BAD_REQUEST)
        collection_file = request.FILES.get("collection_file", None)
        env_file = request.FILES.get("env_file", None)
        message = "File processed successfully."
        # resp_data = {}
        if not collection_file:
            return self.failure_response(
                message="collection_file is required.",
                errors={
                    "detail": ['File is mandatory.']
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        file_type = collection_file.name.split(".")[-1].lower()
        if file_type not in [
            "json",
        ]:
            return self.failure_response(
                message="Invalid file type.",
                errors={
                    "detail": ["Invalid file type. Only JSON files are allowed.."]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        env_file_type = env_file.name.split(".")[-1].lower() if env_file else None
        if env_file and env_file_type not in [
            "json",
        ]:
            return self.failure_response(
                message="Invalid file type.",
                errors={
                    "detail": ["Invalid file type. Only JSON files are allowed.."]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        # rec_counts = self.process_postman_file(collection_file, env_file,project_id)
        collection_file_bs64 = base64.b64encode(collection_file.read()).decode('utf-8')
        env_file_bs64 = base64.b64encode(env_file.read()).decode('utf-8') if env_file else None
        source = collection_file._name
        process_postman_job.delay(collection_file_bs64, env_file_bs64, source, project_id, request.user.id)

        # delay = get_delay_based_on_size(collection_file.size)
        # time.sleep(delay)

        return self.success_response(
            # data=rec_counts,
            message=message,
            status=status.HTTP_200_OK,
        )

    # def process_postman_file(self, postman_file, env_file, project_id):
    #     processor = PostmanProcessor(
    #         postman_url=None, postman_file=postman_file, env_file=env_file
    #     )
    #     result,env_keys = processor.process_collections()
    #     source = postman_file._name
    #     counts = persist_parsed_data(result, "postman", source, project_id, env_keys)

    #     return counts

class ImportSwaggerView(BaseAPIView):

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="Imports test cases from Swagger Document",
        request_body=SwaggerSerializer,
        responses={200: """{
            "status": "success",
            "message": "Swagger processed successfully."
        }""", 500: "Unknown error occurred"},
    )
    @check_permission("testapp.import swagger")
    @exception_handler()
    def post(self, request, *args, **kwargs):
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)
        try:
            project_obj =Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(errors={"project_id": ["Project does not exist."]}, message= ErrorMessage.PROJECT_DOESNOT_EXIST,
            status=status.HTTP_400_BAD_REQUEST)
        swagger_url = request.data.get("swagger_url", None)
        if not swagger_url:
            return self.failure_response(
                    message="swagger_url is required.",
                    errors={
                        "detail": ['swagger_url is required.']
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
           
        # processor = SwaggerProcessor(swagger_url)
        # result = processor.process()
        # rec_counts=persist_parsed_data(result, "swagger", swagger_url, project_id, [])
        process_swagger_job.delay(swagger_url,project_id, project_obj.title, request.user.id)
        message = "Swagger parsed successfully."
        time.sleep(20)
        return self.success_response(
            # data=rec_counts,
            message=message,
            status=status.HTTP_200_OK,
        )


class ImportCSVView(BaseAPIView):
    parser_classes = [MultiPartParser, FormParser]

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="API to download csv template for importing testcases",
        responses={200: """{}""", 500: "Unknown error occurred"},
    )
    @check_permission("testapp.import csv")
    @exception_handler()
    def get(self, request, *args, **kwargs):
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)
        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(errors={"project_id": ["Project does not exist."]}, message= ErrorMessage.PROJECT_DOESNOT_EXIST,
            status=status.HTTP_400_BAD_REQUEST)
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="testcase_template.csv"'
        writer = csv.writer(response)
        writer.writerow(["title","description","path","request_body","header","status","folder_name","method","request_type", "params"])
        writer.writerow(["test case title","description" ,"/api/v1/","{}","{}",200,"payment","post","raw",{}])

        return response

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="Imports test cases from CSV file",
        request_body=CSVSerializer,
        responses={200: """{
            "status": "success",
            "message": "File processed successfully."
        }""", 500: "Unknown error occurred"},
    )
    @exception_handler()
    @check_permission("testapp.import csv")
    def post(self, request, *args, **kwargs):
        project_id = kwargs.get("project_id", None)
        tenant_id = getattr(request, "tenant_id", None)
        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(errors={"project_id": ["Project does not exist."]}, message= ErrorMessage.PROJECT_DOESNOT_EXIST,
            status=status.HTTP_400_BAD_REQUEST)
        import_file = request.FILES.get("file", None)
        message = "File processed successfully."
        resp_data = {}
        if not import_file:
            return self.failure_response(
                message="file is required.",
                errors={
                    "file": ['File is required.']
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        file_type = import_file.name.split(".")[-1].lower()
        if file_type not in [
            "csv",
        ]:
            return self.failure_response(
                message="Invalid file type.",
                errors={
                    "file": ["Invalid file type. Only CSV files are allowed."]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        file_data = self.process_import_tests_file(import_file,project_id)
        delay = get_delay_based_on_size(import_file.size)
        time.sleep(delay)

        return self.success_response(
            # data=resp_data,
            message=message,
            status=status.HTTP_200_OK,
        )


    def process_import_tests_file(self, file,project_id):
        data = []
        try:
            csv_reader = csv.DictReader(file.read().decode("utf-8").splitlines())
            for row in csv_reader:
                request_type = "formdata" if row.get("request_type") == "formdata" else "raw"
                test_dt = {
                    "testcasename":row.get("title"),
                    "description":row.get("description"),
                    "folder_name":row.get("folder_name"),
                    "method":row.get("method"),
                    "req_body":json.loads(row.get("request_body")) if row.get("request_body") else {},
                    "additional_param":{
                        "request_type":request_type,
                        "path":row.get("path"),
                        "header":json.loads(row.get("header")) if row.get("header") else {},
                        "status_code":row.get("status"),
                        "params":json.loads(row.get("params")) if row.get("params") else {},
                        "request":json.loads(row.get("request_body")) if row.get("request_body") else {}
                    }
                   
                }
                data.append(test_dt)
            process_importcsv_tests_job.delay(data,file.name, project_id, self.request.user.id)
            
            return data
        except Exception as e:
            print("error processing csv:",e)
            raise e




class ImportTestInputsCSVView(BaseAPIView):
    parser_classes = [MultiPartParser, FormParser]

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="API to download csv template for testcases inputs",
        responses={200: """{}""", 500: "Unknown error occurred"},
    )
    @exception_handler()
    @check_permission("testapp.add input")
    def get(self, request, *args, **kwargs):
        project_id = kwargs.get("project_id", None)
        test_id = kwargs.get("pk", None)
        tenant_id = getattr(request, "tenant_id", None)
        try:
            Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(errors={"project_id": ["Project does not exist."]}, message= ErrorMessage.PROJECT_DOESNOT_EXIST,
            status=status.HTTP_400_BAD_REQUEST)
        
        try:
            testcase = TestCase.objects.get(id=test_id,project_id=int(project_id))
        except TestCase.DoesNotExist:
            return self.failure_response(errors={"pk": ["Testcase does not exist."]}, message= ErrorMessage.ITEM_NOT_FOUND,
            status=status.HTTP_400_BAD_REQUEST)
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="{testcase.method}_csv_{testcase.testid}_{testcase.id}.csv"'
        writer = csv.writer(response)
        # writer.writerow(["title","description","path","request_body","header","status","folder_name","method","request_type", "params"])
        # writer.writerow(["test case title","description" ,"/api/v1/","{}","{}",200,"payment","post","raw",{}])
        test_input_qs = TestCaseInput.objects.filter(testcase_id=test_id,testcase__project_id=int(project_id))

        prepare_testinput_data(testcase,test_input_qs,writer)
        return response

    @swagger_auto_schema(
        tags=["Test Apis"],
        operation_description="Imports test cases inputs from CSV file",
        request_body=CSVSerializer,
        responses={200: """{
            "status": "success",
            "message": "File processed successfully."
        }""", 500: "Unknown error occurred"},
    )
    @exception_handler()
    @check_permission("testapp.add input")
    def post(self, request, *args, **kwargs):
        project_id = kwargs.get("project_id", None)
        test_id = kwargs.get("pk", None)
        tenant_id = getattr(request, "tenant_id", None)
        try:
            project_ins = Project.objects.get(id=project_id, tenant_id=tenant_id)
        except Project.DoesNotExist:
            return self.failure_response(errors={"project_id": ["Project does not exist."]}, message= ErrorMessage.PROJECT_DOESNOT_EXIST,
            status=status.HTTP_400_BAD_REQUEST)
        
        try:
            testcase = TestCase.objects.get(id=test_id,project_id=int(project_id))
        except TestCase.DoesNotExist:
            return self.failure_response(errors={"pk": ["Testcase does not exist."]}, message= ErrorMessage.ITEM_NOT_FOUND,
            status=status.HTTP_400_BAD_REQUEST)
        
        import_file = request.FILES.get("file", None)
        message = "File processed successfully."
        resp_data = {}
        if not import_file:
            return self.failure_response(
                message="file is required.",
                errors={
                    "file": ['File is required.']
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        file_type = import_file.name.split(".")[-1].lower()
        if file_type not in [
            "csv",
        ]:
            return self.failure_response(
                message="Invalid file type.",
                errors={
                    "file": ["Invalid file type. Only CSV files are allowed."]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        import_file_bs64 = base64.b64encode(import_file.read()).decode('utf-8')
        # io_string = io.StringIO(import_file.read().decode("UTF-8"))
        # reader = csv.DictReader(io_string)
        # input_data = [row for row in reader]

        # upload_testcase_inputs(import_file,project_ins,testcase)
        # process_testcase_addinputs.delay(input_data,testcase.id,project_ins.id)
        process_testcase_addinputs.delay(import_file_bs64,testcase.id,project_ins.id, request.user.id)
        delay = get_delay_based_on_size(import_file.size)
        time.sleep(delay)
        return self.success_response(
            # data=resp_data,
            message=message,
            status=status.HTTP_200_OK,
        )
