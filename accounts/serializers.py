from django.contrib.auth import authenticate, get_user_model
from rest_framework import serializers
from master.serializers import TenantChoiceSerializer
from .models import Tenant

User = get_user_model()


class EmailLoginSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True)

    def validate(self, data):
        user_obj = authenticate(
            request=self.context.get("request"),
            email=data["email"].lower(),  # case insensitive
            password=data["password"],
        )
        if not user_obj:
            raise serializers.ValidationError({"errors": "Invalid email or password."})
        data["user"] = user_obj
        return data


class EmailLoginResponseSerializer(serializers.ModelSerializer):
    is_mfa_enabled = serializers.BooleanField()
    is_mfa_completed = serializers.BooleanField(source="auth_token.is_mfa_completed")
    url = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("auth_token", "is_mfa_enabled", "is_mfa_completed", "url")

    def get_url(self, obj):
        return self.context.get("url", None)


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)


class VerfyForgotPasswordOtpSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    otp = serializers.CharField(required=True)


class AuthPasswordConfirmSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True)
    confirm_password = serializers.CharField(required=True)

    def validate(self, data):
        if data["password"] != data["confirm_password"]:
            raise serializers.ValidationError(
                {"confirm_password": "Passwords do not match."}
            )
        return data


class AuthChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=False)
    password = serializers.CharField(required=True)
    confirm_password = serializers.CharField(required=True)
    is_forceresetpassword = serializers.BooleanField(required=True)

    def validate(self, data):
        user = self.context["request"].user
        is_forceresetpassword = data.get("is_forceresetpassword", False)
        old_password = data.get("old_password", None)
        password = data.get("password", None)
        confirm_password = data.get("confirm_password", None)
        # If the password reset is forced, old_password should be required
        if not is_forceresetpassword:
            # Check old password
            old_password = data.get("old_password", None)
            if not old_password:
                raise serializers.ValidationError(
                    {"old_password": "This field is required "}
                )

            # Ensure old and new passwords are not the same
            if old_password == password:
                raise serializers.ValidationError(
                    "The new password must be different from the old password."
                )

            if not user.check_password(old_password):
                raise serializers.ValidationError(
                    {"old_password": "Old password is incorrect."}
                )

        if data["password"] != data["confirm_password"]:
            raise serializers.ValidationError(
                {"confirm_password": "Passwords do not match."}
            )

        return data


class TOTPVerifyPostSerializer(serializers.Serializer):
    token = serializers.CharField(required=True)


class UserModalSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id","name", "email", "forceresetpassword", "is_superuser")


class GroupPermissionSerializer(serializers.Serializer):
    groups = serializers.ListField(child=serializers.CharField())
    permissions = serializers.ListField(child=serializers.CharField())
    user = UserModalSerializer()
    tenant = TenantChoiceSerializer(many=True)
