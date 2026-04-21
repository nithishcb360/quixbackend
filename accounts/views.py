import secrets

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import Group, Permission
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

# Mfa
from django_otp import devices_for_user
from django_otp.plugins.otp_static.models import StaticDevice
from django_otp.plugins.otp_totp.models import TOTPDevice
from drf_yasg.utils import no_body, swagger_auto_schema
from rest_framework import serializers, status

# from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from master.models import Tenant
from standard.permissions import IsAuthenticatedAndMFAEnabled
from utils.custom_messages import ErrorMessage, SuccessMessage
from utils.core_api import BaseAPIView
from utils.mail_utils import MailUtil
from utils.mfa import create_user_static_device, get_user_static_device
from utils.decorators import check_permission, exception_handler


from .models import CustomToken, TenantGroup
from .serializers import (
    AuthChangePasswordSerializer,
    AuthPasswordConfirmSerializer,
    EmailLoginResponseSerializer,
    EmailLoginSerializer,
    ForgotPasswordSerializer,
    GroupPermissionSerializer,
    TOTPVerifyPostSerializer,
    VerfyForgotPasswordOtpSerializer,
)

User = get_user_model()


# Create your views here.
def get_user_totp_device(user, confirmed=None):
    devices = devices_for_user(user, confirmed=confirmed)
    for device in devices:
        if isinstance(device, TOTPDevice):
            return device


class EmailUserLogin(BaseAPIView):
    permission_classes = (AllowAny,)

    @swagger_auto_schema(
        tags=["Auth API"],
        operation_description=f"Login With Email",
        request_body=EmailLoginSerializer(),
        responses={
            200: EmailLoginResponseSerializer(),
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    def post(self, *args, **kwargs):
        post_serializer = EmailLoginSerializer(
            data=self.request.data, context={"request": self.request}
        )
        if not post_serializer.is_valid():
            return self.failure_response(
                errors=post_serializer.errors,
                message=ErrorMessage.VALIDATION_ERROR,
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_obj = post_serializer.validated_data.get("user", None)
        # Delete Token
        CustomToken.objects.filter(user=user_obj).delete()
        CustomToken.objects.get_or_create(user=user_obj)

        # Mfa-
        device = get_user_totp_device(user_obj)

        if not device:
            user_obj.is_mfa_enabled = False
            device = user_obj.totpdevice_set.create(confirmed=False, name="quix360")
            user_obj.save()

        url = device.config_url if not user_obj.is_mfa_enabled else None
        return self.success_response(
            data=EmailLoginResponseSerializer(
                user_obj, context={"request": self.request, "url": url}
            ).data,
            message=SuccessMessage.LOGIN_SUCCESSFUL,
            status=status.HTTP_200_OK,
        )


class TOTPVerifyView(BaseAPIView):
    """
    Use this endpoint to verify/enable a TOTP device
    """

    permission_classes = [IsAuthenticated]  # here not need custom permission

    class TOTPVerifyResponseSerializer(serializers.Serializer):
        success = serializers.BooleanField(default=False)
        static_tokens = serializers.ListField(child=serializers.CharField())
        show_static = serializers.BooleanField(default=False)

    @swagger_auto_schema(
        tags=["Auth API"],
        operation_description=f"verify/enable a TOTP device",
        request_body=TOTPVerifyPostSerializer(),
        responses={
            200: TOTPVerifyResponseSerializer(),
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    def post(self, request, *args, **kwargs):
        serializer = TOTPVerifyPostSerializer(data=request.data)
        if not serializer.is_valid():
            return self.failure_response(
                errors=serializer.errors,
                message=ErrorMessage.VALIDATION_ERROR,
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_obj = request.user
        auth_token = request.auth
        token = serializer.validated_data.get("token", None)
        device = get_user_totp_device(user_obj)
        if not device:
            return self.failure_response(
                errors={
                    "detail": ["This user has not setup two factor authentication"]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # if auth_token.is_mfa_completed:
        #     return
        static_tokens = []
        show_static = False
        if not device.verify_token(token):
            return self.failure_response(
                message=ErrorMessage.INVALID_MFA_TOKEN,
                errors={"detail": ["Invalid TOTP Token"]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            # Enable -
            if not device.confirmed:
                device.confirmed = True
                # Enable User MFA
                user_obj.is_mfa_enabled = True
                user_obj.save()
                device.save()

                # Create emergency backup codes.
                static_tokens = create_user_static_device(user_obj)
                show_static = True

            # Verify
            # Enable Token MFA Completed
            token_obj = request.auth
            token_obj.is_mfa_completed = True
            token_obj.save()

        return self.success_response(
            data={
                "success": True,
                "static_tokens": static_tokens,
                "show_static": show_static,
            },
            message=SuccessMessage.MFA_SUCCESSFULLY_COMPLETED,
            status=status.HTTP_200_OK,
        )


class LogoutView(BaseAPIView):
    permission_classes = [IsAuthenticatedAndMFAEnabled]

    @swagger_auto_schema(
        tags=["Auth API"],
        request_body=no_body,
        operation_description=f"Logout API, This will delete existing Token for a user.",
        responses={
            200: '{"detail": "User logged out successfully."}',
            500: "Something went wrong.",
        },
    )
    def post(self, request, *args, **kwargs):
        CustomToken.objects.filter(user=request.user).delete()
        return self.success_response(
            data={"detail": "User logged out successfully."},
            message=SuccessMessage.USER_LOGGED_OUT_SUCCESSFULLY,
            status=status.HTTP_200_OK,
        )


class ForgotPasswordView(BaseAPIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        tags=["Auth API"],
        operation_description="",
        request_body=ForgotPasswordSerializer(),
        responses={
            200: '{"success": "true"}',
            400: "Bad syntax or invalid payload",
            500: "Unknown error occured",
        },
    )
    @exception_handler()
    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        if not serializer.is_valid():
            return self.failure_response(
                errors=serializer.errors,
                message=ErrorMessage.VALIDATION_ERROR,
                status=status.HTTP_400_BAD_REQUEST,
            )

        email = serializer.validated_data["email"]
        try:
            user_obj = User.objects.select_related("user_otp").get(email__iexact=email)
            user_otp_obj = user_obj.user_otp
        except User.DoesNotExist:
            return self.failure_response(
                errors={"email": ["Invalid Email"]},
                message=ErrorMessage.USER_DOES_NOT_EXIST,
                status=status.HTTP_400_BAD_REQUEST,
            )

        otp_resend_possible_after_secs = 60
        current_time = timezone.now()

        # OTP can be resent after 1 minute
        if user_otp_obj.otp_created_at:
            time_difference_seconds = (
                current_time - user_otp_obj.otp_created_at
            ).total_seconds()

            if time_difference_seconds < otp_resend_possible_after_secs:
                remaining_seconds = int(
                    otp_resend_possible_after_secs - time_difference_seconds
                )
                return self.failure_response(
                    data={"remaining_seconds": remaining_seconds},
                    errors={"detail": "Otp resent only possible after one minute"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        otp = "".join(secrets.choice("0123456789") for _ in range(6))
        print(otp)
        validity_minute = (
            int(settings.OTP_VALIDITY_IN_SECONDS) / 60
            if int(settings.OTP_VALIDITY_IN_SECONDS) != 0
            else 0
        )
        content = f"Your OTP for password reset is {otp}. It is valid for {validity_minute} minutes."
        # Call Email sent
        MailUtil.send_plain_email(
            content=content,
            subject="Reset Your Password using OTP",
            to_list=[user_obj.email],
        )
        hashed_otp = make_password(otp)
        user_otp_obj.otp = hashed_otp
        user_otp_obj.otp_created_at = current_time
        user_otp_obj.save()

        # Always send 200 to prevent user enumeration attack
        return self.success_response(
            message=SuccessMessage.OTP_SENT_SUCCESSFULLY,
            status=status.HTTP_200_OK,
        )


class VerfyForgotPasswordOTPView(BaseAPIView):
    permission_classes = (AllowAny,)

    class ResponseTokenSerializer(serializers.Serializer):
        token = serializers.CharField()

    @swagger_auto_schema(
        tags=["Auth API"],
        operation_description="",
        request_body=VerfyForgotPasswordOtpSerializer(),
        responses={
            201: '{"detail": "otp verified successfully"}',
            400: "Bad syntax or invalid payload",
            500: "Unknown error occured",
        },
    )
    def post(self, request, *args, **kwargs):
        serializer = VerfyForgotPasswordOtpSerializer(data=request.data)
        if not serializer.is_valid():
            return self.failure_response(
                errors=serializer.errors,
                message=ErrorMessage.VALIDATION_ERROR,
                status=status.HTTP_400_BAD_REQUEST,
            )

        email = serializer.validated_data.get("email", None)
        try:
            user_obj = User.objects.select_related("user_otp").get(email__iexact=email)
            user_otp_obj = user_obj.user_otp
        except User.DoesNotExist:
            return self.failure_response(
                errors={"detail": ["User Not Exist"]},
                message=ErrorMessage.USER_DOES_NOT_EXIST,
                status=status.HTTP_400_BAD_REQUEST,
            )

        time_difference_seconds = (
            timezone.now() - user_otp_obj.otp_created_at
        ).total_seconds()
        if time_difference_seconds >= int(settings.OTP_VALIDITY_IN_SECONDS):
            return self.failure_response(
                errors={
                    "detail": [
                        "The OTP you entered has expired. Please request a new one."
                    ]
                },
                message=ErrorMessage.OTP_HAS_EXPIRED,
                status=status.HTTP_400_BAD_REQUEST,
            )

        hashed_otp = user_otp_obj.otp
        otp = serializer.validated_data.get("otp", None)

        is_valid = check_password(otp, hashed_otp)
        if not is_valid:
            return self.failure_response(
                errors={
                    "detail": ["The OTP you entered is incorrect. Please try again."]
                },
                message=ErrorMessage.INVALID_OTP,
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Create token for resetpassword - Onetime usable
        token = default_token_generator.make_token(user_obj)

        # Returning reset pass link
        return self.success_response(
            data={"token": token},
            message=SuccessMessage.OTP_VALIDATED_SUCCESSFULLY,
            status=status.HTTP_200_OK,
        )


class AuthPasswordConfirmView(BaseAPIView):
    permission_classes = (AllowAny,)

    class KwargsValidationSerializer(serializers.Serializer):
        token = serializers.CharField(required=True)

    @swagger_auto_schema(
        tags=["Auth API"],
        operation_description="",
        request_body=AuthPasswordConfirmSerializer(),
        responses={
            200: '{"detail": "new password created"}',
            400: "Bad syntax or invalid payload",
            500: "Unknown error occured",
        },
    )
    def post(self, request, *args, **kwargs):
        kwargs_serializer = self.KwargsValidationSerializer(data=kwargs)
        if not kwargs_serializer.is_valid():
            return self.failure_response(
                errors=kwargs_serializer.errors,
                message=ErrorMessage.VALIDATION_ERROR,
                status=status.HTTP_400_BAD_REQUEST,
            )

        # uidb64 = kwargs_serializer.validated_data.get("uidb64")
        token = kwargs_serializer.validated_data.get("token")

        serializer = AuthPasswordConfirmSerializer(data=request.data)
        if not serializer.is_valid():
            return self.failure_response(
                errors=serializer.errors,
                message=ErrorMessage.VALIDATION_ERROR,
                status=status.HTTP_400_BAD_REQUEST,
            )

        email = serializer.validated_data.get("email")
        password = serializer.validated_data.get("password")

        # Validate User
        try:
            user_obj = User.objects.select_related("user_otp").get(email__iexact=email)
        except User.DoesNotExist:
            return self.failure_response(
                errors={"detail": ["No user found"]}, status=status.HTTP_400_BAD_REQUEST
            )

        # Validate reset token (it will check the expiration time and one-time usability)
        if not default_token_generator.check_token(user_obj, token):
            return self.failure_response(
                errors={
                    "detail": ["The token you provided is invalid or has expired."]
                },
                message=ErrorMessage.INVALID_MFA_TOKEN,
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_obj.set_password(password)
        user_obj.save()

        # Call Email sent
        MailUtil.send_plain_email(
            content="Password Reset Successful!",
            subject="Quix360: Password Reset Successful!",
            to_list=[user_obj.email],
        )

        return self.success_response(
            message=SuccessMessage.PASSWORD_RESET_SUCCESSFUL, status=status.HTTP_200_OK
        )


class AuthChangePasswordView(BaseAPIView):
    permission_classes = [IsAuthenticatedAndMFAEnabled]

    @swagger_auto_schema(
        tags=["Auth API"],
        operation_description="",
        request_body=AuthChangePasswordSerializer(),
        responses={
            200: '{"detail": "new password created"}',
            400: "Bad syntax or invalid payload",
            500: "Unknown error occured",
        },
    )
    def post(self, request, *args, **kwargs):
        serializer = AuthChangePasswordSerializer(
            data=request.data, context={"request": request}
        )
        if not serializer.is_valid():
            return self.failure_response(
                errors=serializer.errors,
                message=ErrorMessage.VALIDATION_ERROR,
                status=status.HTTP_400_BAD_REQUEST,
            )

        password = serializer.validated_data.get("password")
        user_obj = request.user
        user_obj.set_password(password)
        user_obj.save()

        # Call Email sent
        MailUtil.send_plain_email(
            content="Password Change Successful!",
            subject="Quix360: Password Change Successful!",
            to_list=[user_obj.email],
        )

        return self.success_response(
            message=SuccessMessage.PASSWORD_CHANGE_SUCCESSFUL, status=status.HTTP_200_OK
        )


class StaticTokenVerifyView(BaseAPIView):
    """
    Use this verify a static token
    """

    permission_classes = [IsAuthenticated]  # here not need custom permission

    class StaticTokenVerifySerializer(serializers.Serializer):
        url = serializers.URLField()

    @swagger_auto_schema(
        tags=["Auth API"],
        operation_description=f"verify a static token",
        request_body=TOTPVerifyPostSerializer(),
        responses={
            200: StaticTokenVerifySerializer(),
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    def post(self, request, *args, **kwargs):
        serializer = TOTPVerifyPostSerializer(data=request.data)
        if not serializer.is_valid():
            return self.failure_response(
                errors=serializer.errors,
                message=ErrorMessage.VALIDATION_ERROR,
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_obj = request.user
        token_obj = request.auth
        token = serializer.validated_data.get("token", None)
        device = get_user_static_device(user_obj)
        print("view device", device)
        if not device:
            return self.failure_response(
                errors={
                    "detail": [
                        "This user has not setup two factor Backup authentication"
                    ]
                },
                message=ErrorMessage.MFA_BACKUP_NOT_SET_UP,
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not device.verify_token(token):
            return self.failure_response(
                message=ErrorMessage.INVALID_BACKUP_TOKEN,
                errors={
                    "detail": ["The backup token you entered is incorrect or expired."]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            user_obj.is_mfa_enabled = False
            # Delete old TOTP and Static device
            TOTPDevice.objects.filter(user=user_obj).delete()
            StaticDevice.objects.filter(user=user_obj).delete()
            # Create new Otp device
            totp_device = user_obj.totpdevice_set.create(
                confirmed=False, name="quix360"
            )
            user_obj.save()

        url = totp_device.config_url if not user_obj.is_mfa_enabled else None
        return self.success_response(
            data={"url": url},
            message=SuccessMessage.MFA_STATIC_VALIDATION_SUCCESSFUL,
            status=status.HTTP_200_OK,
        )


# Group And Permssion api
class UserGroupPermissionView(BaseAPIView):
    permission_classes = [IsAuthenticatedAndMFAEnabled]

    @swagger_auto_schema(
        tags=["Auth API"],
        responses={
            # 200: GroupPermissionSerializer(many=True),
            200: GroupPermissionSerializer(),
            400: "Bad Request",
            401: "Unauthorized",
            403: "Forbidden",
            404: "Not Found",
            500: "Internal Server Error",
        },
    )
    def get(self, request, *args, **kwargs):
        user_obj = request.user
        # user group names - ['cldb-admin', 'cldb-manager']
        user_groups = user_obj.groups.all().values_list("name", flat=True)
        # tenant group names - ['admin', 'manager']
        tenant_groups = TenantGroup.objects.filter(
            group__name__in=user_groups
        ).values_list("name", flat=True)

        # Fetching permissions from user groups
        permissions = Permission.objects.filter(
            group__name__in=list(user_groups)
        ).values_list("codename", flat=True)

        tenent_objs = []
        if request.user.is_superuser:
            tenent_objs = Tenant.objects.all()
        else:
            if request.user.tenant:
                tenent_objs = [request.user.tenant]

        serializer = GroupPermissionSerializer(
            {
                "groups": user_groups if user_obj.is_superuser else tenant_groups,
                "permissions": permissions,
                "user": user_obj,
                "tenant": tenent_objs,
            }
        )
        return self.success_response(
            data=serializer.data,
            message=SuccessMessage.DATA_RETRIEVED_SUCCESSFULLY,
            status=status.HTTP_200_OK,
        )


class TOTPDeleteView(BaseAPIView):
    # User should logout after mfa deleting mfa device
    permission_classes = [IsAuthenticatedAndMFAEnabled]

    @swagger_auto_schema(
        tags=["Auth API"],
        operation_description=f"delete mfa device",
        request_body=no_body,
        responses={
            200: '{"detail": "MFA device deleted successfully. Please log in again."}',
            400: "Bad syntax or invalid payload.",
            401: "Invalid credential",
            500: "Something went wrong.",
        },
    )
    @check_permission(
        "accounts.delete mfa device"
    )  # space needed in permission code name
    def post(self, request, *args, **kwargs):
        user_id = kwargs.get("user_id", None)
        try:
            user_obj = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return self.failure_response(
                errors={"user_id": ["User Not Exist"]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Delete old TOTP and Static device
        user_obj.is_mfa_enabled = False
        user_obj.auth_token.delete()
        user_obj.totpdevice_set.all().delete()
        user_obj.staticdevice_set.all().delete()
        user_obj.save()
        # TOTPDevice.objects.filter(user=user_obj).delete()
        # StaticDevice.objects.filter(user=user_obj).delete()
        # CustomToken.objects.filter(user=request.user).delete()
        return self.success_response(
            data={"detail": "MFA device deleted successfully. Please log in again."},
            message=SuccessMessage.MFA_DEVICE_DELETED,
            status=status.HTTP_200_OK,
        )
