import datetime
import os
import time
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from openpyxl import Workbook

from utils import billing as billing_utils
from utils import plate as plate_utils
from utils.response import fail, form_errors, ok
from vehicles.models import Vehicle

from .forms import BillingRuleForm
from .models import Anomaly, BillingRule, OperationLog, ParkingLot, ParkingRecord

DEFAULT_RULE = {
    'free_minutes': 15,
    'first_hour_minutes': 60,
    'first_hour_price': 5.0,
    'subsequent_hour_price': 2.0,
    'round_unit_minutes': 15,
    'daily_cap': 30.0,
}


def _get_active_rule():
    rule = BillingRule.objects.filter(is_active=True).order_by('-id').first()
    if rule:
        return rule.to_dict()
    return dict(DEFAULT_RULE)


def _parse_datetime(value):
    if not value:
        return None
    text = str(value).strip()
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%dT%H:%M'):
        try:
            return datetime.datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _log(operator, action, target, detail=''):
    OperationLog.objects.create(operator=operator, action=action, target=target, detail=detail)


def _occupied_count():
    return ParkingRecord.objects.filter(status=ParkingRecord.STATUS_PARKING).count()


def _flag_overtime_records():
    threshold = timezone.now() - timedelta(hours=24)
    open_records = ParkingRecord.objects.filter(
        status=ParkingRecord.STATUS_PARKING, entry_time__lte=threshold,
    )
    created = 0
    for record in open_records:
        exists = Anomaly.objects.filter(
            parking_record=record,
            anomaly_type=Anomaly.TYPE_OVERTIME,
            status=Anomaly.STATUS_PENDING,
        ).exists()
        if not exists:
            Anomaly.objects.create(
                parking_record=record,
                plate_number=record.plate_number,
                anomaly_type=Anomaly.TYPE_OVERTIME,
                description='车辆在场超过 24 小时未出场',
            )
            created += 1
    return created


# ---------- 页面 ----------

@login_required
def entry_page(request):
    return render(request, 'parking/entry.html', {'threshold': settings.PLATE_CONFIDENCE_THRESHOLD})


@login_required
def exit_page(request):
    return render(request, 'parking/exit.html', {'threshold': settings.PLATE_CONFIDENCE_THRESHOLD})


@login_required
def records_list(request):
    plate = request.GET.get('plate', '').strip()
    status = request.GET.get('status', '').strip()
    start = request.GET.get('start_date', '').strip()
    end = request.GET.get('end_date', '').strip()

    qs = ParkingRecord.objects.select_related('vehicle', 'operator').all()
    if plate:
        qs = qs.filter(plate_number__icontains=plate)
    if status:
        qs = qs.filter(status=status)
    if start:
        qs = qs.filter(entry_time__date__gte=start)
    if end:
        qs = qs.filter(entry_time__date__lte=end)
    qs = qs.order_by('-id')

    paginator = Paginator(qs, 10)
    page_obj = paginator.get_page(request.GET.get('page', 1))
    params = request.GET.copy()
    params.pop('page', None)
    context = {
        'page_obj': page_obj,
        'status_choices': ParkingRecord.STATUS_CHOICES,
        'plate': plate,
        'status': status,
        'start_date': start,
        'end_date': end,
        'query_string': params.urlencode(),
    }
    return render(request, 'parking/records.html', context)


@login_required
def anomalies_list(request):
    status = request.GET.get('status', '').strip()
    qs = Anomaly.objects.select_related('parking_record', 'handled_by').all()
    if status:
        qs = qs.filter(status=status)
    qs = qs.order_by('-id')

    paginator = Paginator(qs, 10)
    page_obj = paginator.get_page(request.GET.get('page', 1))
    params = request.GET.copy()
    params.pop('page', None)
    return render(request, 'parking/anomalies.html', {
        'page_obj': page_obj,
        'status': status,
        'type_choices': Anomaly.TYPE_CHOICES,
        'query_string': params.urlencode(),
    })


@login_required
def billing_rule_page(request):
    rule = BillingRule.objects.filter(is_active=True).order_by('-id').first()
    return render(request, 'parking/billing_rule.html', {'rule': rule})


@login_required
def api_billing_rule(request):
    if request.method != 'POST':
        return fail('请求方法不允许')
    rule = BillingRule.objects.filter(is_active=True).order_by('-id').first()
    form = BillingRuleForm(request.POST, instance=rule)
    if not form.is_valid():
        return fail('校验失败', form_errors(form))
    saved = form.save(commit=False)
    saved.is_active = True
    saved.save()
    _log(
        request.user, '配置计费规则', 'BillingRule',
        f'免费{saved.free_minutes}分/首段{saved.first_hour_price}元/日封顶{saved.daily_cap}元',
    )
    return ok({'rule': saved.to_dict()})


# ---------- Ajax 接口 ----------

@login_required
def api_recognize(request):
    if request.method != 'POST':
        return fail('请求方法不允许')
    image = request.FILES.get('image')
    if not image:
        return fail('请上传图片')
    data = image.read()
    if not data:
        return fail('图片内容为空')

    result = plate_utils.recognize(data)

    ext = os.path.splitext(image.name)[1].lower() or '.jpg'
    name = f'captures/{int(time.time() * 1000)}{ext}'
    default_storage.save(name, ContentFile(data))

    result['image_name'] = name
    result['image_url'] = settings.MEDIA_URL + name
    result['threshold'] = settings.PLATE_CONFIDENCE_THRESHOLD
    result['low_confidence'] = result['confidence'] < settings.PLATE_CONFIDENCE_THRESHOLD
    return ok(result)


@login_required
def api_entry(request):
    if request.method != 'POST':
        return fail('请求方法不允许')

    plate_no = (request.POST.get('plate') or '').strip().upper()
    if not plate_no:
        return fail('车牌号为空')

    image_name = request.POST.get('image_name') or ''
    try:
        confidence = float(request.POST.get('confidence') or 0)
    except ValueError:
        confidence = 0.0
    manual = request.POST.get('manual') in ('true', '1', 'yes')

    lot = ParkingLot.objects.first()
    occupied = _occupied_count()
    if lot and occupied >= lot.total_spaces:
        Anomaly.objects.create(
            plate_number=plate_no,
            anomaly_type=Anomaly.TYPE_LOT_FULL,
            description=f'车位已满（{occupied}/{lot.total_spaces}），拒绝入场',
        )
        return fail('车位已满，拒绝入场')

    now = timezone.now()
    open_record = ParkingRecord.objects.filter(
        plate_number=plate_no, status=ParkingRecord.STATUS_PARKING,
    ).order_by('-id').first()

    if open_record:
        if open_record.entry_time >= now - timedelta(seconds=60):
            return ok({
                'id': open_record.id,
                'idempotent': True,
                'entry_time': open_record.entry_time.strftime('%Y-%m-%d %H:%M:%S'),
            })
        Anomaly.objects.create(
            parking_record=open_record,
            plate_number=plate_no,
            anomaly_type=Anomaly.TYPE_DUPLICATE,
            description='车辆已有在场记录，重复入场',
        )
        return fail('该车牌已有在场记录，重复入场')

    vehicle = Vehicle.objects.filter(plate_number=plate_no).first()
    record = ParkingRecord.objects.create(
        plate_number=plate_no,
        vehicle=vehicle,
        entry_time=now,
        status=ParkingRecord.STATUS_PARKING,
        entry_image=image_name,
        entry_confidence=confidence,
        source=ParkingRecord.SOURCE_MANUAL if manual else ParkingRecord.SOURCE_AUTO,
        operator=request.user,
    )

    if manual:
        Anomaly.objects.create(
            parking_record=record,
            plate_number=plate_no,
            anomaly_type=Anomaly.TYPE_LOW_CONF,
            description='识别置信度不足，人工确认车牌后入场',
        )

    return ok({
        'id': record.id,
        'plate_number': plate_no,
        'entry_time': record.entry_time.strftime('%Y-%m-%d %H:%M:%S'),
    })


def _settle_record(record, exit_time, image_name, confidence, manual, operator):
    rule = _get_active_rule()
    billing = billing_utils.calculate_fee(record.entry_time, exit_time, rule)

    has_monthly = bool(record.vehicle) and record.vehicle.has_active_monthly_card()
    if has_monthly:
        status = ParkingRecord.STATUS_MONTHLY
        amount = Decimal('0.00')
        detail = '有效期内月卡车辆，免收停车费'
    elif billing['free']:
        status = ParkingRecord.STATUS_FREE
        amount = Decimal('0.00')
        detail = billing['detail']
    else:
        status = ParkingRecord.STATUS_PAID
        amount = Decimal(str(billing['amount']))
        detail = billing['detail']

    record.exit_time = exit_time
    record.duration_minutes = Decimal(str(billing['total_minutes']))
    record.amount = amount
    record.billing_detail = detail
    record.status = status
    record.exit_image = image_name
    record.exit_confidence = confidence
    if manual:
        record.source = ParkingRecord.SOURCE_MANUAL
    record.save(update_fields=[
        'exit_time', 'duration_minutes', 'amount', 'billing_detail',
        'status', 'exit_image', 'exit_confidence', 'source',
    ])

    return {
        'id': record.id,
        'amount': str(amount),
        'duration_minutes': billing['total_minutes'],
        'detail': detail,
        'status': status,
        'status_display': record.get_status_display(),
    }


@login_required
def api_exit(request):
    if request.method != 'POST':
        return fail('请求方法不允许')

    plate_no = (request.POST.get('plate') or '').strip().upper()
    if not plate_no:
        return fail('车牌号为空')

    image_name = request.POST.get('image_name') or ''
    try:
        confidence = float(request.POST.get('confidence') or 0)
    except ValueError:
        confidence = 0.0
    manual = request.POST.get('manual') in ('true', '1', 'yes')
    manual_entry_time = _parse_datetime(request.POST.get('manual_entry_time'))

    now = timezone.now()
    record = ParkingRecord.objects.filter(
        plate_number=plate_no, status=ParkingRecord.STATUS_PARKING,
    ).order_by('-id').first()

    if not record:
        if manual_entry_time:
            if manual_entry_time > now:
                return fail('补录入场时间不能晚于当前时间')
            vehicle = Vehicle.objects.filter(plate_number=plate_no).first()
            record = ParkingRecord.objects.create(
                plate_number=plate_no,
                vehicle=vehicle,
                entry_time=manual_entry_time,
                status=ParkingRecord.STATUS_PARKING,
                entry_image=image_name,
                entry_confidence=confidence,
                source=ParkingRecord.SOURCE_MANUAL,
                operator=request.user,
            )
            _log(request.user, '补录入场记录', plate_no, f'补录入场时间 {manual_entry_time}')
        else:
            Anomaly.objects.create(
                plate_number=plate_no,
                anomaly_type=Anomaly.TYPE_NO_ENTRY,
                description='无入场记录直接出场',
            )
            return fail('无入场记录，请人工补录入场时间后结算')

    result = _settle_record(record, now, image_name, confidence, manual, request.user)
    return ok(result)


@login_required
def records_export(request):
    plate = request.GET.get('plate', '').strip()
    status = request.GET.get('status', '').strip()
    start = request.GET.get('start_date', '').strip()
    end = request.GET.get('end_date', '').strip()

    qs = ParkingRecord.objects.select_related('operator').all()
    if plate:
        qs = qs.filter(plate_number__icontains=plate)
    if status:
        qs = qs.filter(status=status)
    if start:
        qs = qs.filter(entry_time__date__gte=start)
    if end:
        qs = qs.filter(entry_time__date__lte=end)
    qs = qs.order_by('-id')

    wb = Workbook()
    ws = wb.active
    ws.title = '停车记录'
    ws.append(['车牌号', '入场时间', '出场时间', '时长(分钟)', '金额(元)', '状态', '来源', '操作员', '计费明细'])
    for r in qs:
        ws.append([
            r.plate_number,
            r.entry_time.strftime('%Y-%m-%d %H:%M:%S'),
            r.exit_time.strftime('%Y-%m-%d %H:%M:%S') if r.exit_time else '',
            str(r.duration_minutes) if r.duration_minutes is not None else '',
            str(r.amount) if r.amount is not None else '',
            r.get_status_display(),
            r.get_source_display(),
            r.operator.username if r.operator else '',
            r.billing_detail,
        ])

    _log(request.user, '导出停车记录', 'Excel', f'共 {qs.count()} 条')

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    response = HttpResponse(
        buf.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = 'attachment; filename="parking_records.xlsx"'
    return response


@login_required
def anomaly_handle(request):
    if request.method != 'POST':
        return fail('请求方法不允许')
    anomaly = Anomaly.objects.filter(pk=request.POST.get('id')).first()
    if not anomaly:
        return fail('异常记录不存在')
    anomaly.status = Anomaly.STATUS_HANDLED
    anomaly.handled_by = request.user
    anomaly.handled_at = timezone.now()
    anomaly.save(update_fields=['status', 'handled_by', 'handled_at'])
    _log(request.user, '处理异常', anomaly.plate_number, anomaly.get_anomaly_type_display())
    return ok()
