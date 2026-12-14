from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    ROLE_ADMIN = 'admin'
    ROLE_CASHIER = 'cashier'
    ROLE_CHOICES = [
        (ROLE_ADMIN, '管理员'),
        (ROLE_CASHIER, '收费员'),
    ]

    role = models.CharField('角色', max_length=20, choices=ROLE_CHOICES, default=ROLE_CASHIER)

    class Meta:
        verbose_name = '用户'
        verbose_name_plural = '用户'

    def is_admin(self):
        return self.role == self.ROLE_ADMIN
