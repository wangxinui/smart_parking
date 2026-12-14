from django.urls import path

from . import views

app_name = 'vehicles'

urlpatterns = [
    path('', views.vehicle_list, name='vehicle_list'),
    path('monthly/', views.monthly_list, name='monthly_list'),
    path('api/vehicle/save/', views.vehicle_save, name='vehicle_save'),
    path('api/vehicle/delete/', views.vehicle_delete, name='vehicle_delete'),
    path('api/monthly/save/', views.monthly_save, name='monthly_save'),
    path('api/monthly/delete/', views.monthly_delete, name='monthly_delete'),
    path('api/monthly/import/', views.monthly_import, name='monthly_import'),
]
