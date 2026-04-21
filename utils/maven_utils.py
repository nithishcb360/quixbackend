import errno
import json
import os
import shutil
import subprocess

from django.conf import settings
from slugify import slugify
from utils.common_utils import get_project_folder_name
from utils.file_manager import RemoteFileManager


class MavenProjectLocalManager:
    """Handles operations related to Maven project creation and file management locally."""

    def __init__(
        self,
    ):
        self.workspace_path = settings.WORKSPACE_PATH
        self.base_dir = settings.BASE_DIR

    def get_project_folder_name(self, client_name, project_name):
        """Generate project folder name based on client and project names."""
        return f'{client_name.replace(" ", "_")}-{project_name.replace(" ", "_")}'

    def move_src_folders_on_local(self, proj_path):
        """Move necessary source folders to the newly generated project folder locally."""
        folder = "src/test/java/"
        source = os.path.join(self.base_dir, "AutomationFiles", folder)
        destination = os.path.join(proj_path, folder)
        allfiles = os.listdir(source)

        for f in allfiles:
            src_path = os.path.join(source, f)
            dst_path = os.path.join(destination, f)
            try:
                if os.path.exists(dst_path):
                    shutil.rmtree(dst_path)
                shutil.copytree(src_path, dst_path)
            except OSError as exc:
                if exc.errno in (errno.ENOTDIR, errno.EINVAL):
                    shutil.copy(src_path, dst_path)
                else:
                    raise

        # Copy pom.xml file
        source_pom_file = os.path.join(self.base_dir, "AutomationFiles", "pom.xml")
        dest_pom_file = os.path.join(proj_path, "pom.xml")
        shutil.copy(source_pom_file, dest_pom_file)

        print("done")

    def generate_maven_project_on_local(
        self,
        group_id,
        artifact_id,
        archetype_group_id="com.intuit.karate",
        archetype_artifact_id="karate-archetype",
        archetype_version="1.4.1",
    ):
        """Generate Maven project locally."""
        command = [
            "mvn",
            "-B",
            "archetype:generate",
            f"-DarchetypeGroupId={archetype_group_id}",
            f"-DarchetypeArtifactId={archetype_artifact_id}",
            f"-DarchetypeVersion={archetype_version}",
            f"-DgroupId={group_id}",
            f"-DartifactId={self.get_project_folder_name(group_id, artifact_id)}",
        ]

        if not os.path.exists(self.workspace_path):
            os.mkdir(self.workspace_path)

        os.chdir(self.workspace_path)

        try:
            subprocess.run(command, check=True)
            proj_path = os.path.join(
                self.workspace_path, self.get_project_folder_name(group_id, artifact_id)
            )
            self.move_src_folders_on_local(proj_path)
        except subprocess.CalledProcessError as e:
            print(f"Error: Maven command returned non-zero exit status {e.returncode}.")
            print(f"Command output:\n{e.output}")


class MavenProjectRemoteManager:
    """Handles operations related to Maven project creation and file management remotely."""

    def __init__(
        self,
    ):
        self.workspace_path = settings.WORKSPACE_PATH
        self.base_dir = settings.BASE_DIR
        self.remote_manager = RemoteFileManager()

    def get_project_folder_name(self, client_name, project_name):
        """Generate project folder name based on client and project names."""
        return f'{client_name.replace(" ", "_")}-{project_name.replace(" ", "_")}'

    def move_src_folders_on_remote(self, proj_path):
        """Move necessary source folders to the remote project folder."""
        folder = "src/test/java/"
        source = os.path.join(self.base_dir, "AutomationFiles", folder)
        # print(source, "source")
        destination = os.path.join(proj_path, folder)
        # print(destination, "destination")

        # Using remote manager to copy the folder
        self.remote_manager.copy_folder_to_remote(source, destination)

        # Copy pom.xml file
        source_pom_file = os.path.join(self.base_dir, "AutomationFiles", "pom.xml")
        dest_pom_file = os.path.join(proj_path, "pom.xml")
        self.remote_manager.copy_file_to_remote(source_pom_file, dest_pom_file)

        print("done")

    def generate_maven_project_on_remote(self, group_id, artifact_id):
        """Generate Maven project on remote server."""
        command = (
            f"/opt/apache-maven/bin/mvn -B archetype:generate -DarchetypeGroupId=com.intuit.karate "
            f"-DarchetypeArtifactId=karate-archetype -DarchetypeVersion=1.4.1 "
            f"-DgroupId={group_id} -DartifactId={self.get_project_folder_name(group_id, artifact_id)}"
        )

        try:
            self.remote_manager.connect()
            self.remote_manager.execute_command(
                f"cd {self.workspace_path} && {command}"
            )
            proj_path = os.path.join(
                self.workspace_path, self.get_project_folder_name(group_id, artifact_id)
            )
            self.move_src_folders_on_remote(proj_path)
        except Exception as e:
            print(f"Error: {e}")
        finally:
            self.remote_manager.disconnect()

    def clean(self, proj_path):
        try:
            self.remote_manager.connect()
            command = "/opt/apache-maven/bin/mvn clean"
            mvn_command = f"cd {proj_path} && {command}"
            self.remote_manager.execute_command(mvn_command)
        except Exception as e:
            print(f"Error during Maven clean: {e}")
        finally:
            self.remote_manager.disconnect()


def delete_maven_project(project):
    try:
        client_name = project.tenant.name
        remote_manager = RemoteFileManager()
        remote_manager.connect()

        remote_directory = os.path.join(
            settings.WORKSPACE_PATH,
            get_project_folder_name(client_name, project.title),
        )
        remote_manager.delete_remote_folder(remote_directory)
    except Exception as e:
        print(e, "error")
    finally:
        remote_manager.disconnect()

        
# class MavenProjectCleaner:
#     def __init__(self, proj_path):
#         self.proj_path = proj_path
#         self.remote_manager = RemoteFileManager()

#     def clean(self):
#         try:
#             self.remote_manager.connect()
#             command = "/opt/apache-maven/bin/mvn clean"
#             mvn_command = f"cd {self.proj_path} && {command}"
#             self.remote_manager.execute_command(mvn_command)
#         except Exception as e:
#             print(f"Error during Maven clean: {e}")
#         finally:
#             self.remote_manager.disconnect()
