from django.db import models
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django_extensions.db.models import (
    TitleSlugDescriptionModel,
    TimeStampedModel,
    TitleDescriptionModel,
)
from django_extensions.db.fields import AutoSlugField
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _
from mptt.models import MPTTModel, TreeForeignKey

# Create your models here.


class Country(models.Model):
    id = models.BigAutoField(primary_key=True, editable=False, db_column="country_id")
    iso_2 = models.CharField(max_length=255, null=True, unique=True)
    iso_3 = models.CharField(max_length=255, null=True)
    country_name = models.CharField(max_length=255, null=True)
    country_code = models.CharField(max_length=255, null=True)
    slug = models.SlugField(max_length=255, null=True)

    class Meta:
        verbose_name = "Country"
        verbose_name_plural = "Countries"
        db_table = "countries"

    def __str__(self):
        return f"{self.country_name}"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.country_name)
        super().save(*args, **kwargs)


class Tenant(TimeStampedModel):
    name = models.CharField(max_length=255)
    slug = AutoSlugField(_('slug'), populate_from='name')
    sub_domain = models.CharField(max_length=255, unique=True, help_text="A unique domain/subdomain for this tenant (e.g., example.com).")
    is_active = models.BooleanField(default=True)
    logo = models.CharField(max_length=255, blank=True, null=True, help_text="")
    email = models.EmailField(blank=True, null=True)
    secondary_email = models.EmailField(blank=True, null=True, unique=True)
    telephone_no = models.CharField(max_length=15, blank=True, null=True)
    contact_no = models.CharField(max_length=15, blank=True, null=True)
    contact_person = models.CharField(max_length=25, blank=True, null=True)
    mac_address = models.CharField(max_length=17, blank=True, null=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    pincode = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=255, blank=True, null=True)
    state = models.CharField(max_length=255, blank=True, null=True)
    country = models.ForeignKey(
        Country, on_delete=models.CASCADE, blank=True, null=True
    )

    class Meta:
        verbose_name = "Tenant"
        verbose_name_plural = "Tenants"
        ordering = ["name"]

    def __str__(self):
        return self.name



class TenantServerInfo(models.Model):
    INSTALL_TYPE_CHOICES = [
        ('cloud', 'Cloud'),
        ('on_premises', 'On Premises'),
    ]
    tenant = models.OneToOneField(Tenant, on_delete=models.CASCADE)
    install_type = models.CharField(choices=INSTALL_TYPE_CHOICES, max_length=20)
    server_id = models.CharField(max_length=255)
    server_host = models.CharField(max_length=255)
    mac_address = models.CharField(max_length=17, blank=True, null=True)
    ip_address = models.GenericIPAddressField(blank=True,null=True)

    class Meta:
        verbose_name = "TenantServerInfo"
        verbose_name_plural = "TenantServerInfos"

    def __str__(self):
        return self.server_id


class TenantLicenseInfo(models.Model):
    LICENSE_TYPE_CHOICES = [
        ('named', 'Named'),
        ('concurrent', 'Concurrent'),
        ('both', 'Both'),
    ]
    EXPIRE_TYPE_CHOICES = [
        ('monthly', 'Monthly'),
        ('quarterly', 'Quarterly'),
        ('yearly', 'Yearly'),
    ]
    tenant = models.OneToOneField(Tenant, on_delete=models.CASCADE)
    license_token = models.CharField(max_length=255, unique=True)
    license_type = models.CharField(choices=LICENSE_TYPE_CHOICES, max_length=20)
    no_of_users = models.PositiveIntegerField()
    no_of_named_users = models.PositiveIntegerField()
    no_of_concurrent_users = models.PositiveIntegerField()
    expire_type = models.CharField(choices=EXPIRE_TYPE_CHOICES, max_length=20)
    expire_date = models.DateField()

    class Meta:
        verbose_name = "TenantLicenseInfo"
        verbose_name_plural = "TenantLicenseInfos"

    def __str__(self):
        return self.license_token



class Plan(TitleSlugDescriptionModel):
    # tenant = models.ForeignKey(Tenant, related_name="plans", on_delete=models.CASCADE)
    base_price = models.DecimalField(max_digits=10, decimal_places=2)
    billing_cycle = models.CharField(
        max_length=50, choices=[("MONTHLY", "Monthly"), ("YEARLY", "Yearly")]
    )
    trial_period_days = models.IntegerField(
        default=0, help_text="Number of days for free trial"
    )
    discount_percent = models.DecimalField(max_digits=10, decimal_places=2)
    discount_amt = models.DecimalField(max_digits=10, decimal_places=2)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=50,
        default="active",
        choices=[("active", "Active"), ("inactive", "Inactive")],
    )
    max_users = models.IntegerField(
        default=100, help_text="The maximum number of users allowed under this plan."
    )
    max_projects = models.IntegerField(
        default=100, help_text="The maximum number of projects allowed under this plan."
    )
    # max_runs = models.IntegerField(default=100, help_text="The maximum number of users allowed under this plan.")

    def __str__(self):
        return self.title

    def get_final_price(self):
        """Calculate the price after discount (if applicable)."""
        if self.discount_percent > 0:
            return self.base_price * (1 - self.discount_percent / 100)
        elif self.discount_amt > 0:
            return self.base_price - self.discount_amt
        return self.base_price


class PlanFeature(models.Model):
    plan = models.ForeignKey(Plan, related_name="features", on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    description = models.TextField()

    class Meta:
        verbose_name = "PlanFeature"
        verbose_name_plural = "PlanFeatures"
        db_table = "plan_features"

    def __str__(self):
        return f"{self.plan.name} - {self.name}"

    def create_permissions(self):
        content_type = ContentType.objects.get_for_model(PlanFeature)
        permission = Permission.objects.create(
            codename=f'can_use_{self.name.replace(" ", "_").lower()}',
            name=f"Can use {self.name} feature",
            content_type=content_type,
        )
        return permission


class Domain(TitleSlugDescriptionModel, TimeStampedModel):
    id = models.BigAutoField(primary_key=True, editable=False, db_column="domain_id")
    tenant = models.ForeignKey(Tenant, related_name="domains", on_delete=models.CASCADE, blank=True, null=True)

    class Meta:
        verbose_name = "domain"
        verbose_name_plural = "domains"
        db_table = "domain"

    def __str__(self):
        return f"{self.title}"


class Platform(TitleSlugDescriptionModel, TimeStampedModel):
    id = models.BigAutoField(primary_key=True, editable=False, db_column="platform_id")
    tenant = models.ForeignKey(
        Tenant, related_name="platforms", blank=True,null=True,on_delete=models.CASCADE
    )

    class Meta:
        verbose_name = "Platform"
        verbose_name_plural = "Platforms"
        db_table = "platform"

    def __str__(self):
        return f"{self.title}"


class Designation(TitleSlugDescriptionModel, TimeStampedModel):
    id = models.BigAutoField(
        primary_key=True, editable=False, db_column="designation_id"
    )
    tenant = models.ForeignKey(Tenant, related_name="desigs", on_delete=models.CASCADE, blank=True, null=True)

    class Meta:
        verbose_name = "Designation"
        verbose_name_plural = "Designations"
        db_table = "designation"

    def __str__(self):
        return f"{self.title}"


class OrgStatus(TitleSlugDescriptionModel, TimeStampedModel):
    id = models.BigAutoField(primary_key=True, editable=False, db_column="orgstatus_id")
    tenant = models.ForeignKey(
        Tenant, related_name="orgstatus", on_delete=models.CASCADE, blank=True, null=True,
    )

    class Meta:
        verbose_name = "orgstatus"
        verbose_name_plural = "orgstatuses"
        db_table = "org_status"

    def __str__(self):
        return f"{self.title}"


class Priority(TitleSlugDescriptionModel, TimeStampedModel):
    id = models.BigAutoField(primary_key=True, editable=False, db_column="priority_id")
    tenant = models.ForeignKey(
        Tenant, related_name="priorities", on_delete=models.CASCADE, blank=True, null=True
    )

    class Meta:
        verbose_name = "priority"
        verbose_name_plural = "priorities"
        db_table = "priority"

    def __str__(self):
        return f"{self.title}"


class OrgLabel(TitleSlugDescriptionModel, TimeStampedModel):
    id = models.BigAutoField(primary_key=True, editable=False, db_column="label_id")
    tenant = models.ForeignKey(Tenant, related_name="labels", on_delete=models.CASCADE, blank=True, null=True,)

    class Meta:
        verbose_name = "label"
        verbose_name_plural = "labels"
        db_table = "label"

    def __str__(self):
        return f"{self.title}"


class Tag(MPTTModel,TitleSlugDescriptionModel, TimeStampedModel):
    id = models.BigAutoField(primary_key=True, editable=False, db_column="tag_id")
    tenant = models.ForeignKey(Tenant, related_name="tags", on_delete=models.CASCADE, blank=True, null=True)
    project = models.ForeignKey("testapp.Project", related_name="proj_tags", on_delete=models.CASCADE, blank=True, null=True)
    parent = TreeForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='children')


    class MPTTMeta:
        order_insertion_by = ['title']
    class Meta:
        verbose_name = "tag"
        verbose_name_plural = "tags"
        db_table = "tag"

    def __str__(self):
        return f"{self.title}"


class JiraConfig(TimeStampedModel):
    tenant = models.ForeignKey(
        Tenant, related_name="jira_configs", on_delete=models.CASCADE
    )
    jira_url = models.URLField(
        help_text="The base URL for your Jira instance (e.g., https://jira.company.com)"
    )
    api_key = models.CharField(max_length=255, help_text="API key for Jira integration")
    username = models.CharField(
        max_length=255, help_text="Username used for Jira authentication"
    )
    project_key = models.CharField(
        max_length=10, help_text="Jira Project key (e.g., 'PROJ')"
    )

    def __str__(self):
        return f"Jira Configuration for {self.project_key}"

    class Meta:
        verbose_name = "Jira Configuration"
        verbose_name_plural = "Jira Configurations"
        db_table = "jira_config"
