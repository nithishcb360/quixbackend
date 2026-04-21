from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import CommandError
from django.db import transaction


def run():
    User = get_user_model()
    name = input("Enter the Name for the superuser: ").strip()
    email = input("Enter the email address for the superuser: ").strip()
    password = input("Enter the password for the superuser: ").strip()

    if "@" not in email:
        print("Error: Invalid email format.")
        return

    if User.objects.filter(email=email).exists():
        print(f"Error: User with this email '{email}' already exists.")
        return

    try:
        with transaction.atomic():


            User.objects.create_superuser(
                name=name,
                email=email,
                password=password,
            )
        print(f"Superuser '{email}' created successfully.")
    except ValidationError as e:
        print(f"Validation error: {e}")
    except Exception as e:
        print(f"An error occurred: {e}")
