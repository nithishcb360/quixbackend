from django.urls import path
from . import views

urlpatterns = [
    # path('designations/', views.DesignationListAPI.as_view(), name='designation-list-create'),
    # path('designations/<int:pk>/', views.DesignationDetailAPI.as_view(), name='designation-detail'),
    # path('tenantchoices/', views.TenantChoiceAPI.as_view(), name='tenants-choice'),
    path('domains/', views.DomainListAPI.as_view(), name='domain-list-create'),
    path('domains/<int:pk>/', views.DomainDetailAPI.as_view(), name='domain-detail'),
    path('tenant/', views.TenantListAPI.as_view(), name='tenant-list-create'),
    path('tenant/<int:pk>/', views.TenantDetailAPI.as_view(), name='tenant-detail'),
    path('tag/', views.TagListAPI.as_view(), name='tag-list-create'),
    path('tag/<int:pk>/', views.TagDetailAPI.as_view(), name='tag-detail'),

]
