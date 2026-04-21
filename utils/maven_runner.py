import csv
import io
import json
import os
import re
import shutil
from django.conf import settings
from django.utils.text import slugify
from quix_automation_api.settings import BASE_DIR
from testapp.models import TestCaseEnv, TestEnvConfig
from utils.common_utils import get_project_folder_name
from utils.file_manager import RemoteFileManager
import urllib.parse

class MavenTestRunner:
    def __init__(self, project, environment, tags, is_auth_req):
        self.project = project
        self.tags = tags
        self.is_auth_req = is_auth_req
        self.remote_manager = RemoteFileManager()
        self.environment = environment
        self.token_type = environment.token_type
        self.auth_type = environment.auth_type
        self.environment_name = environment.slug
        self.project_path = self.get_project_path()
        self.runner_location = os.path.join(
            BASE_DIR, "AutomationFiles/src/test/java/runners/"
        )
        self.karate_config_location = os.path.join(
            BASE_DIR, "AutomationFiles/src/test/java/"
        )
        self.java_code = self.generate_java_code()

    def get_project_path(self):
        client_name = self.project.tenant.name
        return os.path.join(
            settings.WORKSPACE_PATH,
            get_project_folder_name(client_name, self.project.title),
        )

    def generate_java_code(self):
        tags_command = self.format_tags(self.tags)
        project_name = get_project_folder_name(self.project.tenant.name,self.project.title)
        return f"""
            package runners;

            import com.intuit.karate.Results;
            import com.intuit.karate.Runner;
            import net.masterthought.cucumber.Configuration;
            import net.masterthought.cucumber.ReportBuilder;
            import org.apache.commons.io.FileUtils;
            import org.junit.jupiter.api.Test;
            import java.io.File;
            import java.util.ArrayList;
            import java.util.Collection;
            import java.util.List;
            import static org.junit.jupiter.api.Assertions.*;


            public class CucumberReportParallelRunner {{
                public static void generateReport(String karateOutputPath) {{
                    Collection<File> jsonFiles = FileUtils.listFiles(new File(karateOutputPath), new String[]{{"json"}}, true);
                    List<String> jsonPaths = new ArrayList<>(jsonFiles.size());
                    jsonFiles.forEach(file -> jsonPaths.add(file.getAbsolutePath()));
                    Configuration config = new Configuration(new File("target"),
                            "{project_name}");
                    ReportBuilder reportBuilder = new ReportBuilder(jsonPaths, config);
                    reportBuilder.generateReports();
                }}
                @Test
                void testParallel() {{
                    Results results = Runner.path("classpath:testSuit").tags("{tags_command}")
                            .outputCucumberJson(true)
                            .parallel(1);
                    generateReport(results.getReportDir());
                    assertEquals(0, results.getFailCount(), results.getErrorMessages());
                }}

            }}

        """

    def format_tags(self, tags):
        if not tags:
            return "@all"
        return ",".join([f"@{slugify(tag)}" for tag in tags])

    def create_runner_file(self):
        os.makedirs(self.runner_location, exist_ok=True)
        src_runner_path = os.path.join(self.runner_location, "CucumberReportParallelRunner.java")
        dest_runner_path = os.path.join(
            self.project_path,
            "src/test/java/runners/CucumberReportParallelRunner.java",
        )
        with open(src_runner_path, "w") as file:
            file.write(self.java_code)
        self.remote_manager.copy_file_to_remote(src_runner_path, dest_runner_path)

    def update_karate_config(self):
        # ("no_auth","No Auth"),
        #           ("basic_auth","Basic Auth"),
        #           ("bearer_token"
        auth_file_path = os.path.join(self.karate_config_location, "karate-config.js")
        dest_config_path = os.path.join(
            self.project_path,
            "src/test/java/karate-config.js",
        )
        auth_value = self.get_auth_value()
        with open(auth_file_path, "r") as file:
            js_code = file.read()

        modified_js_code = None
        # print(auth_value, 'auth_value',self.auth_type)
        if auth_value:
            if slugify(self.auth_type) == "bearer_token":
                modified_js_code = js_code.replace("var bearerToken = 0", f"var bearerToken = 1")
                if "var basicAuth = 1" in js_code:
                    modified_js_code = js_code.replace("var basicAuth = 1", f"var basicAuth = 0")

                if "var loginwithtoken = 1" in js_code:
                    modified_js_code = js_code.replace("var loginwithtoken = 1", f"var loginwithtoken = 0")

            elif slugify(self.auth_type) == "basic_auth":
                modified_js_code = js_code.replace("var basicAuth = 0", f"var basicAuth = 1")
                if "var bearerToken = 1" in js_code:
                    modified_js_code = js_code.replace("var bearerToken = 1", f"var bearerToken = 0")
                    
                if "var loginwithtoken = 1" in js_code:
                    modified_js_code = js_code.replace("var loginwithtoken = 1", f"var loginwithtoken = 0")

            elif slugify(self.auth_type) == "no_auth":
                modified_js_code = js_code.replace("var loginwithtoken = 0", f"var loginwithtoken = 1")
                
                if "var bearerToken = 1" in js_code:
                    modified_js_code = js_code.replace("var bearerToken = 1", f"var bearerToken = 0")
                
                if "var basicAuth = 1" in js_code:
                    modified_js_code = js_code.replace("var basicAuth = 1", f"var basicAuth = 0")
        else:
            if "var bearerToken = 1" in js_code:
                modified_js_code = js_code.replace("var bearerToken = 1", f"var bearerToken = 0")
            
            if "var basicAuth = 1" in js_code:
                modified_js_code = js_code.replace("var basicAuth = 1", f"var basicAuth = 0")
            
            if "var loginwithtoken = 1" in js_code:
                modified_js_code = js_code.replace("var loginwithtoken = 1", f"var loginwithtoken = 0")


        if modified_js_code:
            with open(auth_file_path, "w") as file:
                file.write(modified_js_code)

            self.remote_manager.copy_file_to_remote(auth_file_path, dest_config_path)
            

    def get_auth_value(self):
        # Check for auth value from DB or default
        # if self.is_auth_req:
        if self.environment.login_url and self.environment.payload:
            return 1
        return 0

    def update_feature_files(self):
        feature_paths = self.get_feature_paths()
        for feature_path in feature_paths:
            feature_code = self.read_and_modify_feature_file(feature_path)
            self.write_feature_file(feature_path, feature_code)

    def get_feature_paths(self):
        feature_folder_path = os.path.join(self.project_path, "src/test/java/testSuit/")
        file_list = []
        for root, dirs, files in os.walk(feature_folder_path):
            for file in files:
                file_list.append(os.path.join(root, file))
        # print(file_list, "file_list")
        return file_list

    def update_url_with_params(self, url, params):
        pattern = r"{{(.*?)}}"

        def replace_placeholder(match):
            placeholder = match.group(1) 
            return str(params.get(placeholder, match.group(0)))

        updated_url = re.sub(pattern, replace_placeholder, url)
        return updated_url
    
    def process_csv_and_update_urls(self, input_csv, env_config_keys):
        with open(input_csv, mode='r+', newline='', encoding='utf-8') as infile:
            reader = csv.DictReader(infile)
            fieldnames = reader.fieldnames

            # io_string = io.StringIO(input_csv)
            # newreader = csv.DictReader(io_string)
            rows = [row for row in reader]
            
            infile.seek(0)
            writer = csv.DictWriter(infile, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:

                path = row.get('path')
                if path:
                    row['path'] = self.update_url_with_params(path, env_config_keys)
                
                params = row.get('param', {})
                if params:
                    params = params.replace("None", "null").replace("True", "true").replace("False", "false")
                    params = json.loads(params.replace("'", '"'))
                    if isinstance(params, dict):
                        row['params'] = {param: env_config_keys.get(param, value) for param, value in params.items()}
                    else:
                        row["params"] = {}

                new_row = {key: value for key, value in row.items() if key in fieldnames}
                    
                writer.writerow(new_row)
                
    def delete_local_files(self, local_folder_path):
        try:
            if os.path.exists(local_folder_path):
                shutil.rmtree(local_folder_path)
                print(f"Deleted folder and its contents: {local_folder_path}")
            else:
                print(f"Folder does not exist: {local_folder_path}")
        except Exception as e:
            print(f"Error deleting folder {local_folder_path}: {str(e)}")

    
    def update_path_params(self):
        # copy_file_to_local()
        remote_data_folder = os.path.join(self.project_path, "src/test/java/data/")
        parent_dir = os.path.dirname(BASE_DIR)
        src_data_folder =  os.path.join(
        parent_dir,f"quix_workspace/{get_project_folder_name(self.project.tenant.name, self.project.title)}_src_data/java/data")
        self.remote_manager.copy_folder_to_local(remote_data_folder,src_data_folder)
        env_config_qs = self.environment.env_keys.all()
        env_config_keys = {config.proj_var.key:config.key_value for config in env_config_qs}
        exclude_files=["environmentDetails.json"]
        for root, dirs, files in os.walk(src_data_folder):
            for file in files:
                if file not in exclude_files:
                    csv_file = os.path.join(root, file)
                    self.process_csv_and_update_urls(csv_file, env_config_keys)
        self.remote_manager.move_directory_to_remote(src_data_folder, remote_data_folder)
        self.delete_local_files(src_data_folder)
        return True

    # def update_path_params(self):
    #     csv_paths = self.get_data_paths()
    #     env_config_keys = {}
    #     for csv_file in csv_paths:
    #         self.process_csv_and_update_urls(csv_file, env_config_keys)
            # print(csv_file,'csv_file')

    def read_and_modify_feature_file(self, feature_path):
        with open(feature_path, "r") as file:
            feature_code = file.read()
        if (
            "Background:" in feature_code
            and "* header Authorization = token_type + ' ' + token" not in feature_code
        ):
            feature_code = feature_code.replace(
                "Background:",
                "Background:\n * header Authorization = token_type + ' ' + token",
            )
        return feature_code

    def write_feature_file(self, feature_path, feature_code):
        with open(feature_path, "w") as file:
            file.write(feature_code)

    def run_maven_commands(self):
        mvn_clean_command = f"cd {self.project_path} && /opt/apache-maven/bin/mvn clean"
        self.remote_manager.execute_command(mvn_clean_command)

        mvn_test_command = f"cd {self.project_path} && /opt/apache-maven/bin/mvn test -Dtest={settings.RUNNER_NAME} -Dkarate.env={self.environment_name} -Dkarate.options='--tags {self.format_tags(self.tags)}'"
        self.remote_manager.execute_command(mvn_test_command)

    def generate_report(self):
        karate_path = os.path.join(
            self.project_path, "target/karate-reports/karate-summary.html"
        )
        report_exist = False
        while not report_exist:
            # Optionally, add a delay or log checking attempts
            # time.sleep(1)
            if self.remote_manager.check_remote_file(karate_path):
                report_exist=True
                break
            
            # print("in loop")
            # pass
        return report_exist, karate_path

    def run_automation(self):
        self.remote_manager.connect()
        try:
            self.create_runner_file()
            self.update_karate_config()
            self.update_path_params()
            # self.update_feature_files()
            self.run_maven_commands()
            report_exist, karate_report_path = self.generate_report()
            return report_exist, karate_report_path
        
        
        except Exception as e:
            raise e
            print("error while running test cases.",e)
            return False, None
        finally:
            self.remote_manager.disconnect()



# def run_automation(project_id, environment, tags):
#     project = Project.objects.get(id=project_id)

#     maven_runner = MavenTestRunner(project, environment, tags)
#     return maven_runner.run_automation()
