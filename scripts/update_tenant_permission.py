from django.db import transaction
from django.contrib.auth.models import Group, Permission
from master.models import Tenant
from utils.tenant_constants import tenant_model_names, tenant_exclude_permissions
def run():
    p = ["run_automation" ,"import_swagger", "import_postman", "import_csv", "can_delete_mfa_device", "run_automation", "add_input"]
    # delete old permissions
    Permission.objects.filter(codename__in=p).delete()

    # set admin permissions
    all_permissions = Permission.objects.all()
    host_admin_group, created = Group.objects.get_or_create(name="hostadmin")
    host_admin_group.permissions.set(all_permissions)

    tenant_objs = Tenant.objects.all()
    for tenant_obj in tenant_objs:
        try:
            group_obj= Group.objects.get(name=f"{tenant_obj.sub_domain.lower()}-admin")
            t_admin_permissions = Permission.objects.filter(
            content_type__model__in=tenant_model_names
            ).exclude(codename__in=tenant_exclude_permissions)
            group_obj.permissions.clear()
            group_obj.permissions.set(t_admin_permissions)
            group_obj.save()
            print(f"tenant permission updated-{tenant_obj.sub_domain}")
        except Group.DoesNotExist:
            print(f"tenant admin not exist-{tenant_obj.sub_domain}")
        