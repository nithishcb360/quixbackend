from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import CommandError
from django.db import transaction
from master.models import Tenant 
from accounts. models import TenantGroup
from django.contrib.auth.models import Group, Permission
from utils.tenant_constants import tenant_model_names, tenant_exclude_permissions

def run():
    User = get_user_model()
    name = input("Enter the Name for the Tenant Admin: ").strip()
    email = input("Enter the email address for the Tenant Admin: ").strip()
    password = input("Enter the password for the Tenant Admin: ").strip()
    tenant_name = input("Enter the Tenant Name: ").strip()
    sub_domain = input("Enter the Sub Dmain for the superuser (e.g., example.com): ").strip()

    if "@" not in email:
        print("Error: Invalid email format.")
        return

    if User.objects.filter(email=email).exists():
        print(f"Error: User with username '{email}' already exists.")
        return

    try:
        with transaction.atomic():
            # Create Tenant
            tenant_obj = Tenant.objects.create(name=tenant_name, sub_domain=sub_domain)
            #  Map tenant to user
            user = User.objects._create_user(
                tenant=tenant_obj,
                name=name,
                email=email,
                password=password,
            )
            # Create Tenant-admin group
            group_obj, created = Group.objects.get_or_create(name=f"{tenant_obj.sub_domain.lower()}-admin")
            t_admin_permissions = Permission.objects.filter(
            content_type__model__in=tenant_model_names
            ).exclude(codename__in=tenant_exclude_permissions)
            group_obj.permissions.set(t_admin_permissions)
            # Map Tenant-admin group to TenantGroup Modal
            TenantGroup.objects.create(
                name="admin",
                tenant=tenant_obj,
                group = group_obj
            )
            user.groups.add(group_obj)
            group_obj.save()
            user.save()
            

        print(f"Superuser '{email}' created successfully.")
        print("=========    super user create finmished    ===========")
    except ValidationError as e:
        print(f"Validation error: {e}")
    except Exception as e:
        print(f"An error occurred: {e}")
