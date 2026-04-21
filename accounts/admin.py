from django.contrib import admin

from .models import TenantGroup, User,CustomToken, UserOtp

# Register your models here.
admin.site.register(User)
admin.site.register(TenantGroup)
admin.site.register(UserOtp)
admin.site.register(CustomToken)
