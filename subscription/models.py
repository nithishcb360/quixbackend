from datetime import timezone
from django.db import models
from accounts.models import User
from django_extensions.db.models import (
    TitleSlugDescriptionModel,
    TimeStampedModel,
    TitleDescriptionModel,
)
from django.utils.text import slugify
from master.models import Plan, Tenant

# Create your models here.

class Subscription(TimeStampedModel):
    tenant = models.ForeignKey(Tenant, related_name="subscriptions", on_delete=models.CASCADE)
    user = models.ForeignKey(User, related_name="subscriptions", on_delete=models.CASCADE)
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE)
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=50, default='active', choices=[('active', 'Active'), ('cancelled', 'Cancelled')])
    renewal_date = models.DateField(null=True, blank=True)
    sub_total = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    gst_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text="GST Percentage to be applied")
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text="Discount Percentage to be applied")
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
  

    @property
    def total_amount(self):
        """Calculate the total amount, including GST and discount."""
        base_price = self.plan.get_final_price()  # After discount
        gst_amount = (base_price * self.gst_percent) / 100
        return base_price + gst_amount
    
    def calculate_gst(self):
        """Calculate GST based on the plan price and gst_percent."""
        gst_amount = (self.plan.price * self.gst_percent) / 100
        return gst_amount


    def renew_subscription(self):
        if self.status == 'cancelled':
            return False  # Subscription can't be renewed if it's cancelled.

        plan_duration = 30 if self.plan.billing_cycle == 'MONTHLY' else 365
        self.start_date = timezone.now().date()
        self.end_date = self.start_date + timezone.timedelta(days=plan_duration)
        self.renewal_date = self.end_date
        self.save()
        return True

    def cancel_subscription(self):
        self.status = 'cancelled'
        self.save()

    class Meta:
        verbose_name = "Subscription"
        verbose_name_plural = "Subscriptions"
        db_table = "subscription"

    def __str__(self):
        return f"{self.user.username} - {self.plan.title} ({self.status})"

class Payment(TimeStampedModel):
    transaction_id = models.CharField(max_length=50, null=True, blank=True)
    tenant = models.ForeignKey(Tenant, related_name="payments", on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    subscription = models.ForeignKey(Subscription, related_name="payments", on_delete=models.CASCADE)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_date = models.DateTimeField(auto_now_add=True)
    payment_method = models.CharField(max_length=50)
    payment_status = models.CharField(max_length=50, choices=[('COMPLETED', 'Completed'), ('PENDING', 'Pending'), ('FAILED', 'Failed')])
    payment_ip_address = models.CharField(max_length=50, null=True, blank=True)
    payment_gateway_reference_id = models.CharField(max_length=50, null=True, blank=True)
    payment_gateway_response = models.JSONField(null=True, blank=True)
    payment_gateway_error_code = models.CharField(max_length=50, null=True, blank=True)
    payment_gateway_error_message = models.TextField(null=True, blank=True)

    def __str__(self):
        return f"Payment {self.id} - {self.amount} {self.payment_status}"
    
    class Meta:
        verbose_name = "Payment"
        verbose_name_plural = "Payments"
        db_table = "payment"

class Invoice(TimeStampedModel):
    tenant = models.ForeignKey(Tenant, related_name="invoices", on_delete=models.CASCADE)
    payment = models.OneToOneField(Payment, on_delete=models.CASCADE, related_name='invoice')
    invoice_number = models.CharField(max_length=100, unique=True)
    issue_date = models.DateTimeField(auto_now_add=True)
    due_date = models.DateField()
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=50, choices=[('PAID', 'Paid'), ('UNPAID', 'Unpaid')])

    def __str__(self):
        return f"Invoice {self.invoice_number} - {self.total_amount} ({self.status})"
    class Meta:
        verbose_name = "Invoice"
        verbose_name_plural = "Invoices"
        db_table = "invoice"
    
