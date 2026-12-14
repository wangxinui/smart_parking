from django.db import models
from django.utils import timezone


class Vehicle(models.Model):
    STATUS_ACTIVE = 'active'
    STATUS_INACTIVE = 'inactive'
    STATUS_CHOICES = [
        (STATUS_ACTIVE, '启用'),
        (STATUS_INACTIVE, '停用'),
    ]

    plate_number = models.CharField('车牌号', max_length=16, unique=True)
    owner_name = models.CharField('车主', max_length=50)
    phone = models.CharField('手机号', max_length=20)
    vehicle_type = models.CharField('车型', max_length=50)
    photo = models.ImageField('车辆照片', upload_to='vehicles/%Y%m/', blank=True, null=True)
    status = models.CharField('状态', max_length=10, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '车辆档案'
        verbose_name_plural = '车辆档案'
        ordering = ['-id']

    def __str__(self):
        return self.plate_number

    def has_active_monthly_card(self):
        today = timezone.now().date()
        return self.monthly_cards.filter(
            status=MonthlyCard.STATUS_ACTIVE,
            start_date__lte=today,
            end_date__gte=today,
        ).exists()


class MonthlyCard(models.Model):
    STATUS_ACTIVE = 'active'
    STATUS_EXPIRED = 'expired'
    STATUS_CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (STATUS_ACTIVE, '有效'),
        (STATUS_EXPIRED, '过期'),
        (STATUS_CANCELLED, '作废'),
    ]

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name='monthly_cards', verbose_name='车辆')
    start_date = models.DateField('生效日期')
    end_date = models.DateField('到期日期')
    amount = models.DecimalField('金额', max_digits=10, decimal_places=2)
    status = models.CharField('状态', max_length=10, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '月卡'
        verbose_name_plural = '月卡'
        ordering = ['-id']

    def __str__(self):
        return f'{self.vehicle.plate_number} 月卡'
