from django.conf import settings
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import BasePermission

from accounts.models import CustomToken, User
from master.models import Tenant
from utils.drf_exception import SubdomainNotFound


def get_subdomain(request):
    if settings.DEBUG:
        return request.headers.get("X-Tenant-Id")
    # host = request.get_host()  # Gets the full domain e.g. "subdomain.quix360.ai"
    # # Split by '.' and get the first part
    # subdomain = host.split(".")[0]
    host = request.headers.get("X-Tenant-Id")  #subdomain 
    return host


class IsAuthenticatedAndMFAEnabled(BasePermission):
    def has_permission(self, request, view):
        # Ensure the user is authenticated
        is_authenticated = request.user and request.user.is_authenticated
        if not is_authenticated:
            return False

        token = request.auth
        if token is None:
            raise AuthenticationFailed("Authentication credentials were not provided.")

        if not settings.DISABLE_MFA:
            # Check if MFA is enabled for the user
            is_mfa_enabled = request.user.is_mfa_enabled
            if not is_mfa_enabled:
                raise AuthenticationFailed("MFA is not enabled")

            # If MFA is enabled, check if MFA is completed
            is_mfa_completed = token.is_mfa_completed
            if not is_mfa_completed:
                raise AuthenticationFailed("MFA is Required")
      
        return True
