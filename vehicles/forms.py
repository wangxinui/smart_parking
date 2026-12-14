import re

from django import forms

from .models import MonthlyCard, Vehicle

# 中国车牌（含新能源 8 位），蓝牌 7 位 / 新能源 8 位
PLATE_RE = re.compile(
    r'^[京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤青藏川宁琼使领]'
    r'[A-HJ-NP-Z][A-HJ-NP-Z0-9]{4,5}[A-HJ-NP-Z0-9挂学警港澳]$'
)


class VehicleForm(forms.ModelForm):
    class Meta:
        model = Vehicle
        fields = ['plate_number', 'owner_name', 'phone', 'vehicle_type', 'photo', 'status']
        widgets = {
            'photo': forms.ClearableFileInput(attrs={'accept': 'image/*'}),
        }

    def clean_plate_number(self):
        plate = self.cleaned_data['plate_number'].strip().upper()
        if not PLATE_RE.match(plate):
            raise forms.ValidationError('车牌号格式不正确')
        return plate


class MonthlyCardForm(forms.ModelForm):
    class Meta:
        model = MonthlyCard
        fields = ['vehicle', 'start_date', 'end_date', 'amount', 'status']
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get('start_date')
        end = cleaned.get('end_date')
        if start and end and end < start:
            self.add_error('end_date', '到期日期不能早于生效日期')
        return cleaned
