from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.contrib.auth.models import Group, Permission


def run():
    User = get_user_model()
    name = input("Enter the Name for the Host Admin: ").strip()
    email = input("Enter the email address for the Host Admin: ").strip()
    password = input("Enter the password for the Host Admin: ").strip()

    if "@" not in email:
        print("Error: Invalid email format.")
        return

    if User.objects.filter(email=email).exists():
        print(f"Error: User with username '{email}' already exists.")
        return

    try:
        with transaction.atomic():
            # Create Host-Admin 
            group_obj, created = Group.objects.get_or_create(name="hostadmin")
            all_permissions = Permission.objects.all()
            # Map all Permission to host-admin
            group_obj.permissions.add(*all_permissions)
            # Create host admin User
            user_obj = User.objects.create_superuser(
                name=name,
                email=email,
                password=password,
            )
            user_obj.groups.add(group_obj)
            user_obj.save()

        print(f"Superuser '{email}' created successfully.")
        print("=========    super user create finmished    ===========")
    except ValidationError as e:
        print(f"Validation error: {e}")
    except Exception as e:
        print(f"An error occurred: {e}")
