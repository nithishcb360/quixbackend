import json
import os
import re

import requests


class PostmanProcessor:
    def __init__(
        self, postman_url=None, postman_file=None, env_url=None, env_file=None
    ):
        self.postman_url = postman_url
        self.postman_file = postman_file
        self.env_url = env_url
        self.env_file = env_file
        self.json_dict = {}
        self.folder_names = {}

    @staticmethod
    def transform_value(key, value):
        if isinstance(value, int):
            return f"integer_{key}"
        if isinstance(value, str):
            return f"string_{key}"
        if isinstance(value, dict):
            return {k: PostmanProcessor.transform_value(k, v) for k, v in value.items()}
        if isinstance(value, list):
            return [PostmanProcessor.transform_value(key, item) for item in value]
        return value

    @staticmethod
    def generate_form_or_urlencoded_json(data):
        return {
            item["key"]: item["src"] if item["type"] == "file" else item["value"]
            for item in data
        }

    @staticmethod
    def generate_raw_json(data):
        clean_json_data = re.sub(r"^\s*//.*\n", "", data, flags=re.MULTILINE)
        clean_json_data = re.sub(r"/\*.*?\*/", "", clean_json_data, flags=re.DOTALL)
        return json.loads(clean_json_data)

    @staticmethod
    def generate_url(url):
        return url.split("?")[0]

    @staticmethod
    def generate_query_param_json(query):
        return {item["key"]: item["value"] for item in query}

    @staticmethod
    def generate_header_json(data):
        return {item["key"]: item["value"] for item in data}

    def check_string_in_json(self,data, search_str):
        if isinstance(data, dict):
            for key, value in data.items():
                if self.check_string_in_json(value, search_str):
                    return True
        elif isinstance(data, list):
            for item in data:
                if self.check_string_in_json(item, search_str):
                    return True
        elif isinstance(data, str):
            return search_str in data
        return False
    
    def populate_folder_name(self, url):
        for folder, data in self.folder_names.items():
            # if json.dumps(url) in data
            if self.check_string_in_json(data,url):
                try:
                    folder = folder.strip("[]").strip()
                except Exception as e:
                    print(f"Error: {str(e)}")
                    folder = "General"
                return folder
            
        return "General"

    def generate_body_json(self, data):
        try:
            if data["mode"] == "raw" and bool(data["raw"]):
                return self.generate_raw_json(data["raw"])
            elif data["mode"] == "formdata" and bool(data["formdata"]):
                return self.generate_form_or_urlencoded_json(data["formdata"])
            elif data["mode"] == "file" and bool(data["file"]):
                return data["file"]
            elif data["mode"] == "urlencoded" and bool(data["urlencoded"]):
                return self.generate_form_or_urlencoded_json(data["urlencoded"])
            else:
                return {}
        except Exception:
            pass

    def prepare_json(self, name: str, data: dict):
        method = data["method"].lower()
        self.json_dict.setdefault(method, [])
        host_entry = {"host": None, "folder_name": None, "request_name": name}
        if data.get("url"):
            host_entry["host"] = self.generate_url(data["url"]["raw"])
            host_entry["base_host"] = data["url"]["host"][0] if data["url"]["host"] else None
            host_entry["folder_name"] = self.populate_folder_name(data["url"]["raw"])
            if "query" in data["url"]:
                host_entry["params"] = self.generate_query_param_json(
                    data["url"]["query"]
                )
        if "auth" in data:
            host_entry["auth"] = data["auth"]
        if "header" in data:
            host_entry["header"] = self.generate_header_json(data["header"])
        if "body" in data:
            host_entry.update(
                {
                    "request_type": data["body"]["mode"],
                    "request": self.generate_body_json(data["body"]),
                }
            )

        self.json_dict[method].append(host_entry)

    def process_request(self, data):
        if isinstance(data, dict):
            for key, value in data.items():
                if key == "request":
                    self.prepare_json(data.get("name", ""), value)
                self.process_request(value)
        elif isinstance(data, list):
            for item in data:
                self.process_request(item)

    def get_folder_names(self, json_data):
        folders = {}
        if "collection" in json_data:
            json_data = json_data["collection"]

        for item in json_data["item"]:
            if "item" in item:
                folder1 = item["name"]

                for sub_item in item.get("item", []):
                    if "item" in sub_item:
                        folder2 = sub_item["name"]
                        sub_fold = f"{folder1}/{folder2}"
                        folders[sub_fold] = sub_item
                    else:
                        folders[folder1] = item
        return folders

    def fetch_data(self, url, file):
        if url and url.startswith(("http://", "https://")):
            response = requests.get(url)
            response.raise_for_status()
            return response.json()
        elif file:
            # return json.load(file.file)
            return json.loads(file)
            
        return None

    def process_collections(self):
        # Fetch Postman and Environment data
        postman_data = self.fetch_data(self.postman_url, self.postman_file)
        env_data = self.fetch_data(self.env_url, self.env_file)

        if not postman_data:
            raise ValueError("No valid postman_url or postman_file provided")

        # Get folder names from Postman collection
        self.folder_names = self.get_folder_names(postman_data)

        # Process the Postman data
        self.process_request(postman_data)
        env_keys = []
        if env_data and "values" in env_data:
            json_string = json.dumps(self.json_dict)
            for detail in env_data["values"]:
                json_string = json_string.replace(
                    f"{{{{{detail['key']}}}}}", detail["value"]
                )
                if detail["value"]:
                    env_keys.append(detail.get("key"))
            self.json_dict = json.loads(json_string)

        elif env_data:
            json_string = json.dumps(self.json_dict)
            for key, val in env_data.items():
                json_string = json_string.replace(f"{{{{{key}}}}}", val)
                if key:
                    env_keys.append(key)

            self.json_dict = json.loads(json_string)

        return self.json_dict,env_keys
