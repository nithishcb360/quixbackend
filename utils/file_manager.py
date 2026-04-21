import logging
import os
from stat import S_ISDIR
import time
import paramiko
from django.conf import settings

logger = logging.getLogger(__name__)


class RemoteFileManager:
    def __init__(self):
        self.ssh = None
        self.scp = None
        self.sftp = None
        self.max_retries = 3
        self.delay = 2

    def connect(self):
        
        retries = 0
        while retries < self.max_retries:
            try:
                self.ssh = paramiko.SSHClient()
                self.ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                self.ssh.connect(
                    settings.REMOTE_IP,
                    username=settings.REMOTE_USERNAME,
                    key_filename=settings.PEM_FILE_PATH,
                    timeout=30,
                )
                self.scp = paramiko.SFTPClient.from_transport(self.ssh.get_transport())
                self.sftp = self.ssh.open_sftp()
                print(f"Connected to {settings.REMOTE_USERNAME}@{settings.REMOTE_IP}")
                return self
            except paramiko.ssh_exception.AuthenticationException:
                print("Authentication failed, please verify your credentials.")
                break
            except paramiko.ssh_exception.NoValidConnectionsError as e:
                print(f"Unable to connect: {str(e)}")
                break
            except Exception as e:
                print(f"Error: {str(e)}")
                print(f"Connection failed, retrying {retries+1}/{self.max_retries}...")
                retries += 1
                # time.sleep(self.delay)  # Wait before retrying

        print(f"Failed to connect after {self.max_retries} attempts.")
        return None
    
    # def ssh_connect_with_retry(hostname, username, password, max_retries=3, delay=5):
    #     retries = 0
    #     while retries < max_retries:
    #         try:
    #             # Create SSH client
    #             ssh = paramiko.SSHClient()
    #             ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())  # Automatically accept unknown hosts

    #             # Attempt to connect
    #             ssh.connect(hostname, username=username, password=password)
                
    #             # If connection is successful, return the SSH client
    #             return ssh
            
    #         except paramiko.ssh_exception.SSHException as e:
    #             print(f"Connection failed, retrying {retries+1}/{max_retries}...")
    #             retries += 1
    #             time.sleep(delay)  # Wait before retrying
                
    #         except Exception as e:
    #             print(f"An error occurred: {e}")
    #             break  # Exit loop if there is a non-retryable error
        
    #     print(f"Failed to connect after {max_retries} attempts.")
    #     return None

    def disconnect(self):
        if self.sftp:
            self.sftp.close()
            print("SFTP session closed.")
        if self.ssh:
            self.ssh.close()
            print("SSH connection closed.")
        if self.scp:
            self.scp.close()
            print("SCP session closed.")

    def execute_command(self, full_command):
        import time

        try:
            # full_command = f'source ~/.bashrc  && source ~/.profile && {command}'
            print(full_command, "full_command")
            # self.ssh.exec_command(full_command)
            stdin, stdout, stderr = self.ssh.exec_command(full_command)
            # stdin, stdout, stderr = self.ssh.exec_command(full_command)
            output = ""
            while not stdout.channel.exit_status_ready():
                if stdout.channel.recv_ready():
                    output += stdout.read().decode("utf-8")
                time.sleep(1)

            output += stdout.read().decode("utf-8")  # Read remaining output
            error = stderr.read().decode("utf-8")
            # Read output and errors
            # output = stdout.read().decode('utf-8')
            # errors = stderr.read().decode('utf-8')
            # if output:
            #     print(f"Command output:\n{output}")
            # if errors:
            #     print(f"Command errors:\n{errors}")
        except Exception as e:
            print(f"Error executing command: {str(e)}")

    def create_remote_directory(self, remote_directory):
        try:
            if not self.check_remote_folder(remote_directory):
                self.ssh.exec_command(f"mkdir -p {remote_directory}")
                print(f"Created directory {remote_directory} on remote system.")
                return True
        except Exception as e:
            print(f"Error creating directory: {str(e)}")

    def create_remote_file(self, remote_file, content=""):
        print(f"creating file on remote {remote_file}")
        try:
            if not self.check_remote_file(remote_file):
                command = f'echo "{content}" > {remote_file}'
                self.ssh.exec_command(command)
                print(f"Created file {remote_file} on remote system.")
                return True
            else:
                print(f"File already exist {remote_file} on remote system.")
                return False
        except Exception as e:
            print(f"Error creating file: {str(e)}")
            return False

    def copy_file_to_remote(self, local_file_path, remote_file_path):
        try:
            self.scp.put(local_file_path, remote_file_path)
            print(f"Copied {local_file_path} to {remote_file_path}.")
        except Exception as e:
            print(f"Error copying file: {str(e)}")

    def copy_directory_to_remote(self, local_directory, remote_directory):
        print(f"Copied {local_directory} to {remote_directory}.")

        try:
            # Recursively copy directory contents
            for dirpath, dirnames, filenames in os.walk(local_directory):
                remote_dir = remote_directory
                # Create remote directory if it doesn't exist
                try:
                    self.scp.stat(remote_dir)
                except FileNotFoundError:
                    self.scp.mkdir(remote_dir)

                for filename in filenames:
                    local_file_path = os.path.join(dirpath, filename)
                    remote_file_path = os.path.join(remote_dir, filename)
                    self.scp.put(local_file_path, remote_file_path)
            print(f"Copied {local_directory} to {remote_directory}")
        except Exception as e:
            print(f"Error copying directory: {str(e)}")

    def copy_folder_to_remote(self, local_folder_path, remote_folder_path):
        try:
            for root, dirs, files in os.walk(local_folder_path):
                for file in files:
                    local_file_path = os.path.join(root, file)
                    relative_path = os.path.relpath(local_file_path, local_folder_path)
                    remote_file_path = os.path.join(remote_folder_path, relative_path)
                    # Create remote directory if it doesn't exist
                    remote_dir = os.path.dirname(remote_file_path)
                    self.ssh.exec_command(f"mkdir -p {remote_dir}")
                    # Copy file to remote directory
                    self.scp.put(local_file_path, remote_file_path)
            print(f"Folder {local_folder_path} copied to {remote_folder_path}")
        except Exception as e:
            print(f"Error: {str(e)}")

    def copy_folder_to_local(self, remote_folder_path, local_folder_path):
        if not self.sftp:
            self.connect()
        try:
            os.makedirs(local_folder_path, exist_ok=True)
            for item in self.sftp.listdir_attr(remote_folder_path):
                remote_item_path = f"{remote_folder_path}/{item.filename}"
                local_item_path = os.path.join(local_folder_path, item.filename)

                if item.st_mode & 0o040000:  # This is a directory
                    self.copy_folder_to_local(remote_item_path, local_item_path)
                else:
                    self.sftp.get(remote_item_path, local_item_path)
                    # print(f"Copied {remote_item_path} to {local_item_path}")
        except Exception as e:
            print(f"Error: {str(e)}")

    def read_remote_file(self, remote_file_path):
        # print(remote_file_path, "remote_file_path")
        try:
            with self.sftp.open(remote_file_path, "r") as remote_file:
                file_content = remote_file.read()

            self.sftp.close()
            return file_content
        except Exception as e:
            print(f"Error: {str(e)}")

    def copy_file_to_local(self, remote_file_path, local_file_path):
        print(f"copy file {remote_file_path} to {local_file_path}")

        try:
            local_folder = os.path.dirname(local_file_path)
            os.makedirs(
                local_folder, exist_ok=True
            )  # Ensure the local direccopy_file_to_localtory exists
            # print("----------------------------->remote_file_path", remote_file_path)
            # if self.check_remote_file(remote_file_path):
            self.sftp.get(remote_file_path, local_file_path)
            print(f"Copied {remote_file_path} to {local_file_path}")
        except Exception as e:
            print(f"Error: {str(e)}")

    def move_file_to_remote(self, local_file_path, remote_file_path):
        try:
            self.scp.put(local_file_path, remote_file_path)
            os.remove(local_file_path)  # Delete local file after successful copy
            print(f"Moved {local_file_path} to {remote_file_path}.")
        except Exception as e:
            print(f"Error moving file: {str(e)}")

    def move_directory_to_remote(self, local_directory, remote_directory):
        try:
            # Recursively copy directory contents
            for dirpath, dirnames, filenames in os.walk(local_directory):
                remote_dir = remote_directory + os.path.relpath(
                    dirpath, local_directory
                )
                # Create remote directory if it doesn't exist
                try:
                    # print(remote_dir,'remote_dir')
                    self.scp.stat(remote_dir)
                except FileNotFoundError:
                    print(f"Directory {remote_dir} not found. Creating it.")
                    self.scp.mkdir(remote_dir)

                for filename in filenames:
                    local_file_path = os.path.join(dirpath, filename)
                    remote_file_path = os.path.join(remote_dir, filename)
                    self.scp.put(local_file_path, remote_file_path)
                    os.remove(
                        local_file_path
                    )  # Delete local file after successful copy
            print(f"Moved {local_directory} to {remote_directory}.")
        except Exception as e:
            print(f"Error moving directory: {str(e)}")

    def check_remote_file_with_data(self, file_path):
        try:
            # Check if file exists on remote server
            stdin, stdout, stderr = self.ssh.exec_command(
                f'test -f {file_path} && echo "exists"'
            )
            if stdout.read().decode().strip() == "exists":
                # If the file exists, retrieve its content
                with self.scp.open(file_path, "r") as remote_file:
                    file_content = remote_file.read()
                return True, file_content
            else:
                return False, None
        except Exception as e:
            print(f"Error checking remote file: {str(e)}")
            if not self.ssh:
                self.connect()
            return False, None

    def check_remote_file(self, file_path):
        try:
            # Check if file exists on remote server
            stdin, stdout, stderr = self.ssh.exec_command(
                f'test -f {file_path} && echo "exists"'
            )
            if stdout.read().decode().strip() == "exists":
                return True
            else:
                return False
        except Exception as e:
            print(f"Error checking remote file: {str(e)}")
            if not self.ssh:
                self.connect()
                
            return False

    def check_remote_folder(self, folder_path):
        try:
            # Check if folder exists on remote server
            stdin, stdout, stderr = self.ssh.exec_command(
                f'test -d {folder_path} && echo "exists"'
            )
            if stdout.read().decode().strip() == "exists":
                return True
            else:
                return False
        except Exception as e:
            print(f"Error checking remote folder: {str(e)}-{folder_path}")
            return False

    def delete_all_files_in_remote_directory(
        self, remote_directory, exclude_files=None
    ):
        try:
            file_list = self.sftp.listdir(remote_directory)
            exclude_files = (
                exclude_files or []
            )  # Initialize to empty list if not provided

            for filename in file_list:
                if filename not in exclude_files:
                    file_path = os.path.join(remote_directory, filename)
                    try:
                        self.sftp.remove(file_path)
                    except IOError:
                        print("unable to delete file",filename)
                        # Handle case where item is a directory
                        pass

            print(
                f"All files deleted in {remote_directory} (excluding: {', '.join(exclude_files)})"
            )
        except Exception as e:
            print(f"Error: {str(e)}")

    def delete_specific_remote_file(self, remote_file_path):
        try:
            self.sftp.remove(remote_file_path)
            print(f"Deleted: {remote_file_path}")
        except IOError:
            print(f"File does not exist: {remote_file_path}")
        except Exception as e:
            print(f"Error: {str(e)}")

    def delete_remote_folder(self, remote_folder):
        try:
            # Check if the folder exists
            if self.path_exists(remote_folder):
                for file_attr in self.sftp.listdir_attr(remote_folder):
                    remote_file_path = os.path.join(remote_folder, file_attr.filename)
                    if S_ISDIR(file_attr.st_mode):  # Check if it's a directory
                        self.delete_remote_folder(
                            remote_file_path
                        )  # Recursively delete the folder
                    else:
                        self.sftp.remove(remote_file_path)  # Delete file
                self.sftp.rmdir(remote_folder)  # Delete the now-empty folder
                print(f"Deleted folder: {remote_folder}")
            else:
                print(f"Folder {remote_folder} does not exist.")
        except Exception as e:
            print(f"Error deleting folder {remote_folder}: {str(e)}")

    def path_exists(self, path):
        try:
            self.sftp.stat(path)
            return True
        except FileNotFoundError:
            return False


import shutil
import os
import subprocess

class LocalFileManager:
    def __init__(self):
        pass
    
    def move_directory(self, source_dir, destination_dir):
        if not os.path.exists(source_dir):
            print(f"Source directory '{source_dir}' does not exist.")
            return
        
        if not os.path.exists(destination_dir):
            os.makedirs(destination_dir)
        
        try:
            if os.path.exists(source_dir) and os.path.isdir(source_dir):
                for item in os.listdir(source_dir):
                    source_item = os.path.join(source_dir, item)
                    destination_item = os.path.join(destination_dir, item)
                    
                    if os.path.exists(destination_item):
                        if os.path.isdir(destination_item):
                            shutil.rmtree(destination_item) 
                        else:
                            os.remove(destination_item) 
                    
                    if os.path.isdir(source_item):
                        shutil.copytree(source_item, destination_item)
                    else:
                        shutil.copy2(source_item, destination_item)
                
                print(f"All files and folders from {source_dir} have been copied to {destination_dir}.")
                
            # print(f"Directory '{source_dir}' successfully moved to '{destination_dir}'.")
        except Exception as e:
            print(f"Error occurred while moving the directory: {e}")


    def delete_directory(self,file_path):
        if os.path.exists(file_path):
            shutil.rmtree(file_path)  # This deletes the source folder
            print(f"Source directory {file_path} deleted.")
        else:
            print(f"Source directory {file_path} does not exist.")


    def run_command(self, command):
       
        try:
            result = subprocess.run(command, shell=True, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            print("Command executed successfully.")
            print("Output:", result.stdout.decode())
            return result.stdout.decode()
        except subprocess.CalledProcessError as e:
            print(f"Error occurred while running the command: {e}")
            print("Error Output:", e.stderr.decode())
            return e.stderr.decode()


