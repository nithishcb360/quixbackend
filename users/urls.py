from django.urls import path

from . import views

urlpatterns = [
    path(
        "users/",
        views.UserListAPI.as_view(),
        name="users",
    ),
    path(
        "users/<pk>/",
        views.UserDetailAPI.as_view(),
        name="user_detail",
    ),
    path(
        "groups/",
        views.TenantGroupListAPI.as_view(),
        name="tenant_groups_list",
    ),
    path(
        "groups/<pk>/",
        views.TenantGroupDetailAPI.as_view(),
        name="tenant_group_detail",
    ),

    path(
        "permissions/",
        views.UserPermissionView.as_view(),
        name="user_permissions",
    ),
]
