from master.models import OrgStatus
from django.db import transaction

def run():
    status_list = ["Success","Failed","Active","Inactive","deleted"]   
    for name in status_list:
        obj, created = OrgStatus.objects.get_or_create(title=name)
    print(f"OrgStatus created successfully.")