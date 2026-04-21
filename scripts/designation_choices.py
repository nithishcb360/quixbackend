from master.models import Designation
from django.db import transaction

def run():
    designation_list = ["Test Manager", "Test Team Lead", "Test Team Member", "Project Manager","Developer"]
    for name in designation_list:
        obj, created = Designation.objects.get_or_create(title=name)

    print(f"Designation created successfully.")