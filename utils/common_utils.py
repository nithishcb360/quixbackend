import os
import json
from django.conf import settings
import hashlib

def generate_hashkey(*args):
    """
    Generate a SHA-256 hash from multiple key values (args).
    The arguments will be concatenated as strings and hashed.
    """
    # Convert all arguments to strings and concatenate
    concatenated_values = ''.join(str(arg) for arg in args)
    
    # Generate SHA-256 hash
    hash_object = hashlib.sha256(concatenated_values.encode('utf-8'))
    return hash_object.hexdigest()  # Return the hexadecimal hash

def get_project_folder_name(client_name, project_name):
    return f'{client_name.replace(" ", "_")}-{project_name.replace(" ", "_")}'


def replace_hyphen(value):
    head_slug = value
    if "-" in value:
        head_slug = value.replace("-", "_")
    else:
        head_slug = value.replace(" ", "_")

    return head_slug

def replace_payload_vals(payload_temp, data_dict):
    for key, value in payload_temp.items():
        if isinstance(value, dict):
            replace_payload_vals(value, data_dict)
        elif isinstance(value, str) and value.startswith("#(") and value.endswith(")"):
            placeholder = value[2:-1]
            if placeholder in data_dict:
                payload_temp[key] = data_dict[placeholder] 

    return payload_temp



def prepare_data_format(data, parent_key=""):
    new_dict = {}
    for key, value in data.items():
        full_key = (
            f"{parent_key}_{key}" if parent_key else key
        )  # Include parent key if exists
        if isinstance(value, dict):
            # Recursive call for nested dictionaries
            new_dict[key] = prepare_data_format(value, full_key)
        else:
            # Assign the placeholder with the full key path
            new_dict[key] = f"#({full_key})"
    return new_dict


def prepare_payload(data, proj_name):
    # data = {
    #         "state_id": "#(state_id)",
    #         "data": {
    #         "name": "#(name)",
    #         "email": "#(email)",
    #         "phone": "#(phone)",
    #         "address": "#(address)"
    #         },
    #         "tribute_type_id": "#(tribute_type_id)"
    # }

    new_dict = prepare_data_format(data)
    proj_path = os.path.join(settings.WORKSPACE_PATH, proj_name)
    folder = "src/test/java/jsonPayloads/payload_1.json"
    dest_payload_path = os.path.join(proj_path, folder)

    json_data = json.dumps(new_dict, indent=4)

    with open(dest_payload_path, "w") as json_file:
        json_file.write(json_data)


def get_keys(data, parent_key=""):
    keys = []
    if isinstance(data, dict):
        for key, value in data.items():
            full_key = f"{parent_key}_{key}" if parent_key else key
            # print(key, isinstance(value, dict), '------000---')
            if isinstance(value, dict):
                keys.extend(get_keys(value, full_key))
            else:
                keys.append(full_key)
    return keys

def get_key_values(req_data,all_keys, parent_key="",keyvalues={}):
    keys = []
    # keyvalues = {}
    if isinstance(req_data, dict):
        for key, value in req_data.items():
            full_key = f"{parent_key}_{key}" if parent_key else key
            if isinstance(value, dict):
                keys.extend(get_key_values(value,all_keys, full_key, keyvalues))
            else:
                keys.append(full_key)
                keyvalues.update({full_key:value})

    return [ keyvalues.get(key) for key in all_keys]
    # return list(keyvalues.values())


def get_values(data, keys):
    values = []

    def extract_values(d, keys):
        if isinstance(d, dict):
            for key, value in d.items():
                if isinstance(value, dict):
                    extract_values(value, keys)
                elif key in keys:
                    values.append(value)

    extract_values(data, keys)
    return values


def get_nested_values(data, keys):
    values = []

    def extract_values(d, keys):
        if isinstance(d, dict):
            for key, value in d.items():
                if isinstance(value, dict):
                    extract_values(value, keys)
                elif key in keys:
                    values.append(value)

    extract_values(data, keys)
    return values


def extract_values_from_json(headers, json_data):
    def get_value_from_path(data, path):
        try:
            keys = path.split(".")
            for key in keys:
                data = data[key]
            return data
        except (KeyError, TypeError):
            return ""  # Return an empty string if the key doesn't exist

    # Extract values for each header
    return [get_value_from_path(json_data, header) for header in headers]


def get_delay_based_on_size(file_size):
        if file_size < 1 * 1024 * 1024: # Less than 1 MB
            return 20
        elif file_size < 10 * 1024 * 1024:  # Between 1MB and 10MB
            return 30
        else:  # Larger than 10MB
            return 50