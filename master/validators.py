import re
from rest_framework import serializers

def sub_domain_validator(value):
    """
    1. No spaces
    2. No special characters (only lowercase letters and numbers allowed)
    3. Must be lowercase
    4. Must not start or end with '_'
    """
    if " " in value:
        raise serializers.ValidationError("Field should not contain spaces.")
    
    if not re.match(r'^[a-z0-9]+$', value):
        raise serializers.ValidationError("Field should contain only lowercase letters and numbers.")
    
    if value.startswith("_") or value.endswith("_"):
        raise serializers.ValidationError("Field should not start or end with an underscore (_).")

    return value

