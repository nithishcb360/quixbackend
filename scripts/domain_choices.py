from master.models import Domain
from django.db import transaction

def run():
    domain_list = ["e-Commerce", "Fintech"]
    for name in domain_list:
        obj, created = Domain.objects.get_or_create(title=name)
    print(f"Domain created successfully.")