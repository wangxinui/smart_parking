import datetime

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Sum
from django.db.models.functions import ExtractHour
from django.shortcuts import render
from django.utils import timezone

from parking.models import Anomaly, ParkingLot, ParkingRecord
from parking.views import _flag_overtime_records
from vehicles.models import Vehicle


@login_required
def index(request):
    _flag_overtime_records()

    today = timezone.now().date()
    week_start = today - datetime.timedelta(days=6)

    today_entries = ParkingRecord.objects.filter(entry_time__date=today).count()
    today_exits = ParkingRecord.objects.filter(exit_time__date=today).count()

    occupied = ParkingRecord.objects.filter(status=ParkingRecord.STATUS_PARKING).count()
    lot = ParkingLot.objects.first()
    total_spaces = lot.total_spaces if lot else 0
    occupancy_rate = round(occupied / total_spaces * 100, 1) if total_spaces else 0

    today_income = ParkingRecord.objects.filter(
        exit_time__date=today,
    ).aggregate(s=Sum('amount'))['s'] or 0

    pending_anomalies = Anomaly.objects.filter(status=Anomaly.STATUS_PENDING).count()

    # 近 7 日收入趋势（折线）
    income_dates = []
    income_values = []
    for i in range(6, -1, -1):
        d = today - datetime.timedelta(days=i)
        income_dates.append(d.strftime('%m-%d'))
        s = ParkingRecord.objects.filter(exit_time__date=d).aggregate(s=Sum('amount'))['s'] or 0
        income_values.append(round(float(s), 2))

    # 车型分布（饼图）
    type_rows = Vehicle.objects.values('vehicle_type').annotate(c=Count('id')).order_by('-c')
    type_data = [{'name': r['vehicle_type'], 'value': r['c']} for r in type_rows]

    # 24 小时进场分布（柱状，近 7 日）
    hour_counts = [0] * 24
    hour_rows = (
        ParkingRecord.objects
        .filter(entry_time__date__gte=week_start, entry_time__date__lte=today)
        .annotate(h=ExtractHour('entry_time'))
        .values('h')
        .annotate(c=Count('id'))
    )
    for r in hour_rows:
        if r['h'] is not None:
            hour_counts[r['h']] = r['c']

    context = {
        'today_entries': today_entries,
        'today_exits': today_exits,
        'occupied': occupied,
        'total_spaces': total_spaces,
        'occupancy_rate': occupancy_rate,
        'today_income': today_income,
        'pending_anomalies': pending_anomalies,
        'income_dates': income_dates,
        'income_values': income_values,
        'type_data': type_data,
        'hour_counts': hour_counts,
    }
    return render(request, 'dashboard/index.html', context)
