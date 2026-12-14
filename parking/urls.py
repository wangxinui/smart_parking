from django.urls import path

from . import views

app_name = 'parking'

urlpatterns = [
    path('entry/', views.entry_page, name='entry'),
    path('exit/', views.exit_page, name='exit'),
    path('records/', views.records_list, name='records'),
    path('anomalies/', views.anomalies_list, name='anomalies'),
    path('billing-rule/', views.billing_rule_page, name='billing_rule'),
    path('api/billing-rule/', views.api_billing_rule, name='api_billing_rule'),
    path('api/recognize/', views.api_recognize, name='api_recognize'),
    path('api/entry/', views.api_entry, name='api_entry'),
    path('api/exit/', views.api_exit, name='api_exit'),
    path('api/records/export/', views.records_export, name='records_export'),
    path('api/anomaly/handle/', views.anomaly_handle, name='anomaly_handle'),
]
