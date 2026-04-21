import re

from django.contrib.auth import get_user_model
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin
from rest_framework.exceptions import AuthenticationFailed

from master.models import Tenant
from standard.authentications import CustomTokenAuthentication
from utils.custom_messages import ErrorMessage
from utils.tenant_utils import get_subdomain

User = get_user_model()


class TenantMiddleware(MiddlewareMixin):

    EXCLUDE_PATHS = {
        "/api/v1/master/tenant/",
        "/api/v1/auth/mfa/verify/",
        "/api/v1/auth/login/",
        "/api/v1/auth/logout/",
        "/api/v1/auth/change/password/",
        "/api/v1/auth/forgot/password/",
        "/api/v1/auth/forgot/password/otpverify/",
        "/api/v1/auth/groups/permissions/",
        "/api/v1/auth/mfa/static/verify/",
    }

    EXCLUDE_PATTERNS = [
        r"^/api/v1/auth/mfa/delete/\d+/",
        r"^/api/v1/auth/forgot/password/confirm/[\w-]+/",
    ]

    def process_request(self, request):
        auth = request.headers.get("Authorization")
        if not auth:
            return None

        # Company Filter kwargs
        tenant_sub_domain = get_subdomain(request)
        request.tenant_sub_domain = tenant_sub_domain
        path = request.path_info

        # Skip excluded paths
        if self._is_excluded_path(path):
            return None

        # Check if path matches any excluded patterns
        if self._matches_exclude_patterns(path):
            return None

        try:
            # Attempt to authenticate using the custom token authentication
            user, _ = CustomTokenAuthentication().authenticate(request)
        except AuthenticationFailed as e:
            return JsonResponse(
                {
                    "errors": ["Invalid token."],
                    "message": "Invalid token.",
                },
                status=401,
            )
        # Skip if user is not authenticated (view will handle this)
        if not user.is_authenticated:
            return None

        if user.is_superuser:
            # tenant_id_param = request.GET.get("tenant_id", None)
            tenant_subdomain = request.headers.get("X-Tenant-Id")
            if not tenant_subdomain:
                return JsonResponse(
                    {
                        "errors": ["Tenant Id Required "],
                        "message": ErrorMessage.VALIDATION_ERROR,
                    },
                    status=400,
                )

            try:
                tenant_obj = Tenant.objects.get(sub_domain__iexact=tenant_subdomain)
            except Tenant.DoesNotExist:
                return JsonResponse(
                    {
                        "errors": ["Tenant Not Exist"],
                        "message": ErrorMessage.ITEM_NOT_FOUND,
                    },
                    status=403,
                )

            request.tenant_id = tenant_obj.id

        else:  # not superuser check user should be in same company
            try:
                user_obj = User.objects.select_related("tenant").get(
                    id=user.id, tenant__sub_domain__iexact=tenant_sub_domain
                )

            except User.DoesNotExist:
                return JsonResponse(
                    {
                        "errors": ["You do not have permission to access this tenant."],
                        "message": ErrorMessage.TENANT_VALIDATION,
                    },
                    status=403,
                )
            request.tenant_id = user_obj.tenant.id

        return None

    def _is_excluded_path(self, path):
        return path in self.EXCLUDE_PATHS

    def _matches_exclude_patterns(self, path):
        return any(re.match(pattern, path) for pattern in self.EXCLUDE_PATTERNS)
