from django.contrib import admin

from .models import Anomaly, BillingRule, OperationLog, ParkingLot, ParkingRecord


@admin.register(ParkingLot)
class ParkingLotAdmin(admin.ModelAdmin):
    list_display = ('name', 'total_spaces', 'address')


@admin.register(BillingRule)
class BillingRuleAdmin(admin.ModelAdmin):
    list_display = (
        'free_minutes', 'first_hour_minutes', 'first_hour_price',
        'subsequent_hour_price', 'round_unit_minutes', 'daily_cap', 'is_active',
    )


@admin.register(ParkingRecord)
class ParkingRecordAdmin(admin.ModelAdmin):
    list_display = ('plate_number', 'entry_time', 'exit_time', 'amount', 'status', 'operator')
    list_filter = ('status', 'source')
    search_fields = ('plate_number',)


@admin.register(Anomaly)
class AnomalyAdmin(admin.ModelAdmin):
    list_display = ('plate_number', 'anomaly_type', 'status', 'handled_by', 'handled_at')
    list_filter = ('anomaly_type', 'status')


@admin.register(OperationLog)
class OperationLogAdmin(admin.ModelAdmin):
    list_display = ('operator', 'action', 'target', 'created_at')
