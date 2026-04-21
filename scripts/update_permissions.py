from django.db import transaction
from django.contrib.auth.models import Group, Permission
from utils.tenant_constants import tenant_exclude_permissions, tenant_model_names

def run():
    group_obj, created = Group.objects.get_or_create(name="hostadmin")
    all_permissions = Permission.objects.all()
    group_obj.permissions.add(*all_permissions)
    print("updated hostadmin permissions.")

    tenant_group_obj, created = Group.objects.get_or_create(name="admin")
    t_admin_permissions = Permission.objects.filter(
        content_type__model__in=tenant_model_names
    ).exclude(codename__in=tenant_exclude_permissions)

    tenant_group_obj.permissions.set(t_admin_permissions)
    tenant_group_obj.save()
    print("updated admin permissions.")

