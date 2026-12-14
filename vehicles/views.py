import datetime
from decimal import Decimal, InvalidOperation

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import render
from django.utils import timezone
from openpyxl import load_workbook

from parking.models import OperationLog
from utils.response import fail, form_errors, ok

from .forms import MonthlyCardForm, VehicleForm
from .models import MonthlyCard, Vehicle


@login_required
def vehicle_list(request):
    q = request.GET.get('q', '').strip()
    qs = Vehicle.objects.all()
    if q:
        qs = qs.filter(
            Q(plate_number__icontains=q)
            | Q(owner_name__icontains=q)
            | Q(phone__icontains=q)
        )

    today = timezone.now().date()
    active_card = MonthlyCard.objects.filter(
        vehicle=OuterRef('pk'),
        status=MonthlyCard.STATUS_ACTIVE,
        start_date__lte=today,
        end_date__gte=today,
    )
    qs = qs.annotate(has_monthly=Exists(active_card)).order_by('-id')

    paginator = Paginator(qs, 10)
    page_obj = paginator.get_page(request.GET.get('page', 1))
    params = request.GET.copy()
    params.pop('page', None)
    return render(request, 'vehicles/vehicle_list.html', {
        'page_obj': page_obj, 'q': q, 'query_string': params.urlencode(),
    })


@login_required
def vehicle_save(request):
    if request.method != 'POST':
        return fail('请求方法不允许')
    pk = request.POST.get('id') or None
    instance = Vehicle.objects.filter(pk=pk).first() if pk else None
    form = VehicleForm(request.POST, request.FILES, instance=instance)
    if not form.is_valid():
        return fail('校验失败', form_errors(form))
    vehicle = form.save()
    action = '编辑车辆' if instance else '新增车辆'
    OperationLog.objects.create(
        operator=request.user, action=action, target=vehicle.plate_number,
        detail=f'车主:{vehicle.owner_name}',
    )
    return ok({
        'id': vehicle.id,
        'plate_number': vehicle.plate_number,
        'has_monthly': vehicle.has_active_monthly_card(),
    })


@login_required
def vehicle_delete(request):
    if request.method != 'POST':
        return fail('请求方法不允许')
    vehicle = Vehicle.objects.filter(pk=request.POST.get('id')).first()
    if not vehicle:
        return fail('车辆不存在')
    plate = vehicle.plate_number
    vehicle.delete()
    OperationLog.objects.create(operator=request.user, action='删除车辆', target=plate)
    return ok()


@login_required
def monthly_list(request):
    q = request.GET.get('q', '').strip()
    qs = MonthlyCard.objects.select_related('vehicle').all()
    if q:
        qs = qs.filter(vehicle__plate_number__icontains=q)
    qs = qs.order_by('-id')
    paginator = Paginator(qs, 10)
    page_obj = paginator.get_page(request.GET.get('page', 1))
    params = request.GET.copy()
    params.pop('page', None)
    return render(request, 'vehicles/monthly_list.html', {
        'page_obj': page_obj, 'q': q, 'query_string': params.urlencode(),
        'vehicles': Vehicle.objects.filter(status=Vehicle.STATUS_ACTIVE).order_by('plate_number'),
    })


@login_required
def monthly_save(request):
    if request.method != 'POST':
        return fail('请求方法不允许')
    pk = request.POST.get('id') or None
    instance = MonthlyCard.objects.filter(pk=pk).first() if pk else None
    form = MonthlyCardForm(request.POST, instance=instance)
    if not form.is_valid():
        return fail('校验失败', form_errors(form))
    card = form.save()
    action = '编辑月卡' if instance else '新增月卡'
    OperationLog.objects.create(
        operator=request.user, action=action, target=card.vehicle.plate_number,
        detail=f'{card.start_date}~{card.end_date} 金额{card.amount}',
    )
    return ok({'id': card.id})


@login_required
def monthly_delete(request):
    if request.method != 'POST':
        return fail('请求方法不允许')
    card = MonthlyCard.objects.filter(pk=request.POST.get('id')).first()
    if not card:
        return fail('月卡不存在')
    plate = card.vehicle.plate_number
    card.delete()
    OperationLog.objects.create(operator=request.user, action='作废月卡', target=plate)
    return ok()


def _parse_date(value):
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str):
        text = value.strip()
        for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%Y.%m.%d'):
            try:
                return datetime.datetime.strptime(text, fmt).date()
            except ValueError:
                continue
    return None


def _parse_amount(value):
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, AttributeError, ValueError):
        return None


def _find_col(header, keyword):
    for i, h in enumerate(header):
        if keyword in str(h or ''):
            return i
    return None


@login_required
def monthly_import(request):
    if request.method != 'POST':
        return fail('请求方法不允许')
    excel = request.FILES.get('file')
    if not excel:
        return fail('请上传 Excel 文件')

    try:
        wb = load_workbook(excel, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
    except Exception:
        return fail('无法读取 Excel 文件')

    if not rows:
        return fail('Excel 内容为空')

    header = [str(x or '') for x in rows[0]]
    col_plate = _find_col(header, '车牌')
    if col_plate is not None:
        col_start = _find_col(header, '生效') if _find_col(header, '生效') is not None else _find_col(header, '开始')
        col_end = _find_col(header, '到期') if _find_col(header, '到期') is not None else _find_col(header, '结束')
        col_amount = _find_col(header, '金额') if _find_col(header, '金额') is not None else _find_col(header, '费用')
        data_rows = rows[1:]
    else:
        col_plate, col_start, col_end, col_amount = 0, 1, 2, 3
        data_rows = rows

    if None in (col_start, col_end, col_amount):
        return fail('缺少必要列：需包含 车牌号/生效日期/到期日期/金额')

    imported = 0
    skipped_existing = 0
    skipped_no_vehicle = 0
    errors = []

    for i, row in enumerate(data_rows, start=2):
        try:
            plate = str(row[col_plate] or '').strip().upper()
            if not plate:
                errors.append(f'第{i}行：车牌为空')
                continue
            start = _parse_date(row[col_start])
            end = _parse_date(row[col_end])
            amount = _parse_amount(row[col_amount])
            if not start or not end:
                errors.append(f'第{i}行：日期格式错误')
                continue
            if end < start:
                errors.append(f'第{i}行：到期日期早于生效日期')
                continue
            if amount is None:
                errors.append(f'第{i}行：金额格式错误')
                continue

            vehicle = Vehicle.objects.filter(plate_number=plate).first()
            if not vehicle:
                skipped_no_vehicle += 1
                continue

            overlap = vehicle.monthly_cards.filter(
                status=MonthlyCard.STATUS_ACTIVE,
                start_date__lte=end,
                end_date__gte=start,
            ).exists()
            if overlap:
                skipped_existing += 1
                continue

            MonthlyCard.objects.create(
                vehicle=vehicle, start_date=start, end_date=end,
                amount=amount, status=MonthlyCard.STATUS_ACTIVE,
            )
            imported += 1
        except Exception as exc:  # noqa: BLE001
            errors.append(f'第{i}行：{exc}')

    OperationLog.objects.create(
        operator=request.user, action='导入月卡', target='Excel',
        detail=f'成功{imported} 跳过已有{skipped_existing} 无车辆{skipped_no_vehicle} 错误{len(errors)}',
    )
    return ok({
        'imported': imported,
        'skipped_existing': skipped_existing,
        'skipped_no_vehicle': skipped_no_vehicle,
        'errors': errors[:20],
    })
