from master.models import Priority
from django.db import transaction

def run():
    priority_list = ["Low", "Medium", "High"] 
    for name in priority_list:
        obj, created = Priority.objects.get_or_create(title=name)
    print(f"Priority created successfully.")