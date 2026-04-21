from master.models import Platform
from django.db import transaction

def run():
    platform_list = ["Mobile", "Web"]
    for name in platform_list:
        obj, created = Platform.objects.get_or_create(title=name)
    print(f"Platform created successfully.")