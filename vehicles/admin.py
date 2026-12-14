from django.contrib import admin

from .models import MonthlyCard, Vehicle


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ('plate_number', 'owner_name', 'phone', 'vehicle_type', 'status')
    search_fields = ('plate_number', 'owner_name', 'phone')


@admin.register(MonthlyCard)
class MonthlyCardAdmin(admin.ModelAdmin):
    list_display = ('vehicle', 'start_date', 'end_date', 'amount', 'status')
    list_filter = ('status',)
