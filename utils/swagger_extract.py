import json
import re
from urllib.parse import urlparse

import requests


class SwaggerProcessor:
    def __init__(self, url):
        self.url = url
        self.json_data = None
        self.host_url = None

    def get_url_scheme(self, u):
        return urlparse(u).scheme

    def fetch_swagger_data(self):
        try:
            response = requests.get(self.url)
            response.raise_for_status()
            self.json_data = response.json()
            # print(self.json_data,"json_data")
            self.host_url = (
                self.get_url_scheme(self.url)
                + "://"
                + self.json_data.get("host","")
                + self.json_data.get("basePath","")
            ) if self.json_data.get("host") else self.json_data.get("basePath","")
        except requests.exceptions.RequestException as e:
            # raise e
            print(f"Error fetching Swagger data: {str(e)}")

    def extract_request(self, json_data, path_key):
        if "properties" not in json_data[path_key]:
            return f'#({json_data[path_key]["type"]})'
        return {
            key: (
                self.extract_request(json_data, val["$ref"].split("/")[-1])
                if "$ref" in val
                else f'#({val["type"]}_{key})'
            )
            for key, val in json_data[path_key]["properties"].items()
            if "readOnly" not in val or not val["readOnly"]
        }

    def extract_headers(self, json_data):
        return json_data["name"], f'#({json_data["type"]}_{json_data["name"]})'

    def extract_data(self, param_list):
        param_dict = {}
        for detail in param_list:
            param_dict[detail["name"]] = f'#({detail["type"]}_{detail["name"]})' if detail.get("type") else detail.get("name")
        return param_dict

    def extract_params(self, param_type, key, operation, path_dict, is_param=False):
        params = (
            [p for p in operation if p["in"] == param_type]
            if is_param
            else [p for p in operation.get("parameters", []) if p["in"] == param_type]
        )
        if params:
            path_dict[key] = self.extract_data(params)
            if param_type == "formData":
                path_dict["request_type"] = "formData"

    def form_json(self):
        if not self.json_data:
            self.json_data = {}
        json_data = {
            "host": self.json_data.get("host"),
            "schemes": ";".join(
                self.json_data.get("schemes", [self.get_url_scheme(self.url)])
            ),
            "basePath": self.json_data.get("basePath"),
        }

        if "securityDefinitions" in self.json_data:
            json_data["securityDefinitions"] = {
                k: self.extract_headers(v)[1]
                for k, v in self.json_data["securityDefinitions"].items()
                if v.get("in") == "header"
            }

        for path, details in self.json_data.get("paths",{}).items():
            method_list = []
            for method, operation in details.items():
                if method != "parameters":
                    method_list.append(method)
                    api_path = self.host_url + path
                    api_path = re.sub(r"(?<!:)//+", "/", api_path)
                    path_dict = {"path": api_path,"path_wo_base_url":path}
                    headers = {
                        h[0]: h[1]
                        for h in (
                            self.extract_headers(p)
                            for p in operation.get("parameters", [])
                            if p["in"] == "header"
                        )
                    }
                    if headers:
                        path_dict["header"] = headers

                    if any(p["in"] == "body" for p in operation.get("parameters", [])):
                        body_param = next(
                            p for p in operation["parameters"] if p["in"] == "body"
                        )
                        ref_key = (
                            body_param["schema"]["$ref"]
                            if "$ref" in body_param["schema"]
                            else body_param["schema"]["items"]["$ref"]
                        ).split("/")[-1]
                        path_dict["request"] = self.extract_request(
                            self.json_data["definitions"], ref_key
                        )
                        path_dict["request_type"] = "body"

                    self.extract_params("formData", "request", operation, path_dict)
                    self.extract_params("path", "path_params", operation, path_dict)
                    self.extract_params("query", "params", operation, path_dict)

                    if "responses" in operation:
                        path_dict["responses"] = list(operation["responses"].keys())
                    path_dict["folder_name"] = (
                        operation["tags"][0] if operation["tags"][0] else "General"
                    )

                    json_data.setdefault(method, []).append(path_dict)

                elif method == "parameters":
                    for method in method_list:
                        for jsond in json_data[method]:
                            if jsond and jsond["path"] == path:
                                if any(p["in"] == "body" for p in operation):
                                    body_param = next(
                                        p for p in operation if p["in"] == "body"
                                    )
                                    ref_key = (
                                        body_param["schema"]["$ref"]
                                        if "$ref" in body_param["schema"]
                                        else body_param["schema"]["items"]["$ref"]
                                    ).split("/")[-1]
                                    jsond["request"] = self.extract_request(
                                        self.json_data["definitions"], ref_key
                                    )
                                    jsond["request_type"] = "body"

                                self.extract_params(
                                    "formData", "request", operation, path_dict, True
                                )
                                self.extract_params(
                                    "path", "path_params", operation, path_dict, True
                                )
                                self.extract_params(
                                    "query", "params", operation, path_dict, True
                                )

        return json_data

    def process(self):
        self.fetch_swagger_data()
        # print(self.json_data, "jsondataaaaaa")
        return self.form_json()


# def process_swagger_url(swagger_url=None):
#     processor = SwaggerProcessor(swagger_url)
#     json_data = processor.process()
#     return json_data
