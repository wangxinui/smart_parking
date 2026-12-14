from django.conf import settings
from django.db import models


class ParkingLot(models.Model):
    name = models.CharField('车场名称', max_length=100)
    total_spaces = models.PositiveIntegerField('总车位数', default=100)
    address = models.CharField('地址', max_length=200, blank=True)

    class Meta:
        verbose_name = '车场'
        verbose_name_plural = '车场'

    def __str__(self):
        return self.name


class BillingRule(models.Model):
    free_minutes = models.PositiveIntegerField('免费时长(分钟)', default=15)
    first_hour_minutes = models.PositiveIntegerField('首段时长(分钟)', default=60)
    first_hour_price = models.DecimalField('首段单价(元)', max_digits=10, decimal_places=2, default=5)
    subsequent_hour_price = models.DecimalField('后续单价(元/小时)', max_digits=10, decimal_places=2, default=2)
    round_unit_minutes = models.PositiveIntegerField('计费单位(分钟)', default=15)
    daily_cap = models.DecimalField('日封顶(元)', max_digits=10, decimal_places=2, default=30)
    is_active = models.BooleanField('启用', default=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '计费规则'
        verbose_name_plural = '计费规则'

    def __str__(self):
        return f'计费规则(免费{self.free_minutes}分/首段{self.first_hour_price}元/日封顶{self.daily_cap}元)'

    def to_dict(self):
        return {
            'free_minutes': self.free_minutes,
            'first_hour_minutes': self.first_hour_minutes,
            'first_hour_price': float(self.first_hour_price),
            'subsequent_hour_price': float(self.subsequent_hour_price),
            'round_unit_minutes': self.round_unit_minutes,
            'daily_cap': float(self.daily_cap),
        }


class ParkingRecord(models.Model):
    STATUS_PARKING = 'parking'
    STATUS_PAID = 'paid'
    STATUS_FREE = 'free'
    STATUS_MONTHLY = 'monthly'
    STATUS_ABNORMAL = 'abnormal'
    STATUS_CHOICES = [
        (STATUS_PARKING, '在场'),
        (STATUS_PAID, '已收费'),
        (STATUS_FREE, '免费'),
        (STATUS_MONTHLY, '月卡'),
        (STATUS_ABNORMAL, '异常'),
    ]

    SOURCE_AUTO = 'auto'
    SOURCE_MANUAL = 'manual'
    SOURCE_CHOICES = [
        (SOURCE_AUTO, '自动识别'),
        (SOURCE_MANUAL, '人工录入'),
    ]

    plate_number = models.CharField('车牌号', max_length=16, db_index=True)
    vehicle = models.ForeignKey(
        'vehicles.Vehicle', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='parking_records', verbose_name='车辆档案',
    )
    entry_time = models.DateTimeField('入场时间')
    exit_time = models.DateTimeField('出场时间', null=True, blank=True)
    duration_minutes = models.DecimalField('时长(分钟)', max_digits=10, decimal_places=1, null=True, blank=True)
    amount = models.DecimalField('金额(元)', max_digits=10, decimal_places=2, null=True, blank=True)
    billing_detail = models.TextField('计费明细', blank=True)
    status = models.CharField('状态', max_length=10, choices=STATUS_CHOICES, default=STATUS_PARKING)
    entry_image = models.ImageField('入口抓拍图', upload_to='records/%Y%m/', blank=True)
    exit_image = models.ImageField('出口抓拍图', upload_to='records/%Y%m/', blank=True)
    entry_confidence = models.FloatField('入场置信度', default=0)
    exit_confidence = models.FloatField('出场置信度', null=True, blank=True)
    source = models.CharField('来源', max_length=10, choices=SOURCE_CHOICES, default=SOURCE_AUTO)
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        related_name='parking_records', verbose_name='操作员',
    )
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '停车记录'
        verbose_name_plural = '停车记录'
        ordering = ['-id']

    def __str__(self):
        return f'{self.plate_number} {self.get_status_display()}'


class Anomaly(models.Model):
    TYPE_NO_ENTRY = 'no_entry'
    TYPE_DUPLICATE = 'duplicate_entry'
    TYPE_OVERTIME = 'overtime'
    TYPE_LOW_CONF = 'low_confidence'
    TYPE_LOT_FULL = 'lot_full'
    TYPE_CHOICES = [
        (TYPE_NO_ENTRY, '无入场记录'),
        (TYPE_DUPLICATE, '重复入场'),
        (TYPE_OVERTIME, '超时未出场'),
        (TYPE_LOW_CONF, '识别低置信'),
        (TYPE_LOT_FULL, '车位已满'),
    ]

    STATUS_PENDING = 'pending'
    STATUS_HANDLED = 'handled'
    STATUS_CHOICES = [
        (STATUS_PENDING, '未处理'),
        (STATUS_HANDLED, '已处理'),
    ]

    parking_record = models.ForeignKey(
        ParkingRecord, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='anomalies', verbose_name='关联记录',
    )
    plate_number = models.CharField('车牌号', max_length=16, blank=True, db_index=True)
    anomaly_type = models.CharField('异常类型', max_length=20, choices=TYPE_CHOICES)
    description = models.TextField('说明', blank=True)
    status = models.CharField('处理状态', max_length=10, choices=STATUS_CHOICES, default=STATUS_PENDING)
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='handled_anomalies', verbose_name='处理人',
    )
    handled_at = models.DateTimeField('处理时间', null=True, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '异常记录'
        verbose_name_plural = '异常记录'
        ordering = ['-id']

    def __str__(self):
        return f'{self.plate_number} {self.get_anomaly_type_display()}'


class OperationLog(models.Model):
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        related_name='operation_logs', verbose_name='操作人',
    )
    action = models.CharField('动作', max_length=50)
    target = models.CharField('对象', max_length=100)
    detail = models.TextField('明细', blank=True)
    created_at = models.DateTimeField('时间', auto_now_add=True)

    class Meta:
        verbose_name = '操作日志'
        verbose_name_plural = '操作日志'
        ordering = ['-id']

    def __str__(self):
        return f'{self.action} {self.target}'
