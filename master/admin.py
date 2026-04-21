from django.contrib import admin
from .models import Tenant

from master.models import (
    Tenant,
    Country,
    Plan,
    PlanFeature,
    Domain,
    OrgLabel,
    OrgStatus,
    Designation,
    Platform,
    Priority,
    Tag
)

# Register your models here.


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):

    search_fields = (
        "country_name",
        "country_code",
    )
    list_display_links = ("id", "country_name", "country_code")
    list_display = (
        "id",
        "iso_2",
        "iso_3",
        "country_name",
        "country_code",
        "slug",
    )
    ordering = ("country_code",)


@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):

    search_fields = (
        "name",
        "sub_domain",
        "email",
        "slug",
    )
    list_display_links = ("id", "name", "sub_domain")
    list_display = (
        "id",
        "name",
        "sub_domain",
        "slug",
        "email",
        "is_active",
        "logo",
        "contact_no",
        "mac_address",
        "ip_address",
        "address",
        "pincode",
        "city",
        "state",
        "country",
    )
    ordering = ("sub_domain",)


class PlanFeaturenline(admin.TabularInline):
    model = PlanFeature
    extra = 2


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    inlines = [PlanFeaturenline]

    search_fields = ("title",)
    list_display_links = ("id", "title")
    list_display = (
        "id",
        "title",
        "slug",
        "description",
        "base_price",
        "billing_cycle",
        "trial_period_days",
        "discount_percent",
        "discount_amt",
        "price",
        "status",
        "max_users",
        "max_projects",
    )
    ordering = ("title",)


@admin.register(Domain)
class DomainAdmin(admin.ModelAdmin):

    search_fields = ("title",)
    list_display_links = ("id", "title")
    list_display = (
        "id",
        "title",
        "slug",
        "description",
        "tenant",
        "created",
        "modified",
    )
    list_filter = ("tenant",)
    ordering = ("title",)


@admin.register(Platform)
class PlatformAdmin(admin.ModelAdmin):

    search_fields = ("title",)
    list_display_links = ("id", "title")
    list_display = (
        "id",
        "title",
        "slug",
        "description",
        "tenant",
        "created",
        "modified",
    )
    list_filter = ("tenant",)
    ordering = ("title",)


@admin.register(Priority)
class PriorityAdmin(admin.ModelAdmin):

    search_fields = ("title",)
    list_display_links = ("id", "title")
    list_display = (
        "id",
        "title",
        "slug",
        "description",
        "tenant",
        "created",
        "modified",
    )
    list_filter = ("tenant",)
    ordering = ("title",)


@admin.register(OrgLabel)
class OrgLabelAdmin(admin.ModelAdmin):

    search_fields = ("title",)
    list_display_links = ("id", "title")
    list_display = (
        "id",
        "title",
        "slug",
        "description",
        "tenant",
        "created",
        "modified",
    )
    list_filter = ("tenant",)
    ordering = ("title",)

# @admin.register(Priority)
# class PriorityAdmin(admin.ModelAdmin):

#     search_fields = ("title",)
#     list_display_links = ("id", "title")
#     list_display = (
#         "id",
#         "title",
#         "slug",
#         "description",
#         "tenant",
#         "created",
#         "modified",
#     )
    # list_filter = ("tenant",)
    # ordering = ("title",)


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):

    search_fields = ("title",)
    list_display_links = ("id", "title")
    list_display = (
        "id",
        "title",
        "slug",
        "parent",
        "project",
        "tenant",
        "created",
        "modified",
    )
    list_filter = ("project","tenant",)
    ordering = ("title",)


@admin.register(OrgStatus)
class OrgStatusAdmin(admin.ModelAdmin):

    search_fields = ("title",)
    list_display_links = ("id", "title")
    list_display = (
        "id",
        "title",
        "slug",
        "description",
        "tenant",
        "created",
        "modified",
    )
    list_filter = ("tenant",)
    ordering = ("title",)


@admin.register(Designation)
class DesignationAdmin(admin.ModelAdmin):

    search_fields = ("title",)
    list_display_links = ("id", "title")
    list_display = (
        "id",
        "title",
        "slug",
        "description",
        "tenant",
        "created",
        "modified",
    )
    list_filter = ("tenant",)
    ordering = ("title",)
