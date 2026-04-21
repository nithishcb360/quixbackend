import json
import os
from collections import defaultdict

from django.conf import settings
from slugify import slugify

from testapp.models import HeaderValues, TestEnvConfig
from utils.common_utils import replace_hyphen
from utils.file_manager import RemoteFileManager


class FileManager:
    """Class for handling file operations locally and remotely."""

    def save_json_file(self, file_path, data):
        """Save data to a JSON file."""
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, "w") as json_file:
            json.dump(data, json_file, indent=4)

    def load_json_file(self, file_path):
        """Load data from a JSON file."""
        with open(file_path, "r") as file:
            return json.load(file)

    def move_file_to_remote(self, local_file_path, remote_file_path, remote_manager):
        """Move file to remote location."""
        remote_manager.move_file_to_remote(local_file_path, remote_file_path)

    def move_directory_to_remote(self, local_dir, remote_dir, remote_manager):
        """Move directory to remote location."""
        remote_manager.move_directory_to_remote(local_dir, remote_dir)

    def check_and_load_remote_file(self, remote_file_path, remote_manager):
        """Check if file exists on remote, then load it."""
        exists, data = remote_manager.check_remote_file_with_data(remote_file_path)
        if exists:
            return json.loads(data.decode("utf-8"))
        return {}


class EnvironmentDetailsManager:
    """Class for managing environment details operations."""

    def __init__(self, project, env_obj):
        self.project = project
        self.env_obj = env_obj
        self.tenant_name = project.tenant.name
        self.parent_dir = os.path.dirname(settings.BASE_DIR)
        self.src_data_folder = f"quix_workspace/{self.get_project_folder_name(self.tenant_name, project.title)}_src_data/java/data"
        self.env_file_dir = os.path.join(self.parent_dir, self.src_data_folder)
        self.env_file_name = "environmentDetails.json"
        self.file_manager = FileManager()
        self.remote_manager = RemoteFileManager()

    def get_project_folder_name(self, tenant_name, project_name):
        """Generate project folder name based on client and project names."""
        return f'{tenant_name.replace(" ", "_")}-{project_name.replace(" ", "_")}'

    def _prepare_env_details(self):
        """Prepare environment details by fetching and structuring required data."""
        # env_qs = TestEnvConfig.objects.filter(test_env=self.env_obj)
        # env_details = {test_env.proj_var.key: test_env.key_value for test_env in env_qs if test_env.proj_var}
        # env_details.update({"baseUrl": self.env_obj.base_url})
        env_details = {"baseUrl": self.env_obj.base_url}
        return env_details

    def _update_env_data(self, existing_data, env_details):
        """Update existing environment data with new details."""
        existing_data.update({self.env_obj.slug: env_details})
        return existing_data

    def save_env_details(self):
        """Save environment details to local and remote locations."""
        env_details = self._prepare_env_details()
        file_path = os.path.join(self.env_file_dir, self.env_file_name)
        os.makedirs(os.path.dirname(file_path), exist_ok=True)

        # Check for authentication details and headers

        if self.env_obj.login_url:
            payload = {}
            if self.env_obj.payload:
                payload = {
                    key.lower(): value for key, value in self.env_obj.payload.items()
                }
            payload["path"] = self.env_obj.login_url
            payload["token_key_name"] = self.env_obj.token_key_name
            payload["token_type"] = self.env_obj.token_type.title() if self.env_obj.token_type else None
            payload["auth_type"] = self.env_obj.auth_type
            payload["payload"] = self.env_obj.payload
            env_details.update({"auth": payload})

        # Add headers
        header = HeaderValues.objects.filter(env=self.env_obj)
        header_dict = {
            replace_hyphen(header_key.proj_header.key): header_key.value
            for header_key in header
        }
        env_details.update({"headers": header_dict})
        if settings.CONNECT_TO_REMOTE:
            self.remote_manager.connect()
            # Remote and local file handling
            remote_file_path = os.path.join(
                settings.WORKSPACE_PATH,
                self.get_project_folder_name(self.tenant_name, self.project.title),
                settings.TEST_ENV_PATH,
            )

            existing_data = self.file_manager.check_and_load_remote_file(
                remote_file_path, self.remote_manager
            )
            updated_data = self._update_env_data(existing_data, env_details)
            # print(updated_data,'updated_data')
            self.file_manager.save_json_file(file_path, updated_data)
            self.remote_manager.move_file_to_remote(file_path, remote_file_path)
            self.remote_manager.disconnect()


class PayloadManager:
    """Class to manage payloads creation and storage."""

    def __init__(self, proj_name):
        self.proj_name = proj_name
        self.proj_path = os.path.join(settings.WORKSPACE_PATH, proj_name)
        self.folder = "src/test/java/jsonPayloads/payload_1.json"

    def prepare_data_format(self, data, parent_key=""):
        """Prepare the data format by adding placeholder paths for keys."""
        new_dict = {}
        for key, value in data.items():
            full_key = f"{parent_key}<{key}" if parent_key else key
            if isinstance(value, dict):
                new_dict[key] = self.prepare_data_format(value, full_key)
            else:
                new_dict[key] = f"#({full_key})"
        return new_dict

    def prepare_payload(self, data):
        """Prepare the payload and save it to the local file system."""
        new_dict = self.prepare_data_format(data)
        dest_payload_path = os.path.join(self.proj_path, self.folder)

        # Save payload
        self._save_payload(dest_payload_path, new_dict)

    def _save_payload(self, dest_payload_path, data):
        """Helper function to save payload data."""
        json_data = json.dumps(data, indent=4)
        with open(dest_payload_path, "w") as json_file:
            json_file.write(json_data)
