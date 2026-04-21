from django.urls import path

from . import views

urlpatterns = [
    path("login/", views.EmailUserLogin.as_view(), name="user_login"),
    # mfa
    path("mfa/verify/", views.TOTPVerifyView.as_view(), name="mfa_verify"),
    path("logout/", views.LogoutView.as_view(), name="user_logout"),
    path(
        "change/password/", views.AuthChangePasswordView.as_view(), name="change_pass"
    ),
    path("forgot/password/", views.ForgotPasswordView.as_view(), name="forgot_pass"),
    path(
        "forgot/password/otpverify/",
        views.VerfyForgotPasswordOTPView.as_view(),
        name="forgot_pass_otp_verify",
    ),
    path(
        "forgot/password/confirm/<token>/",
        views.AuthPasswordConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    # mfa backuptoken
    path(
        "mfa/static/verify/",
        views.StaticTokenVerifyView.as_view(),
        name="mfa_static_verify",
    ),
    path(
        "mfa/<int:user_id>/resetmfa/",
        views.TOTPDeleteView.as_view(),
        name="mfa_delete_view",
    ),
    # Groups - Permissions
    path(
        "groups/permissions/",
        views.UserGroupPermissionView.as_view(),
        name="group_permissions",
    ),
]
