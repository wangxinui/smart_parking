from django import forms

from .models import BillingRule


class BillingRuleForm(forms.ModelForm):
    class Meta:
        model = BillingRule
        fields = [
            'free_minutes', 'first_hour_minutes', 'first_hour_price',
            'subsequent_hour_price', 'round_unit_minutes', 'daily_cap',
        ]
        widgets = {
            'free_minutes': forms.NumberInput(attrs={'min': 0, 'step': 1}),
            'first_hour_minutes': forms.NumberInput(attrs={'min': 1, 'step': 1}),
            'first_hour_price': forms.NumberInput(attrs={'min': 0, 'step': '0.01'}),
            'subsequent_hour_price': forms.NumberInput(attrs={'min': 0, 'step': '0.01'}),
            'round_unit_minutes': forms.NumberInput(attrs={'min': 1, 'step': 1}),
            'daily_cap': forms.NumberInput(attrs={'min': 0, 'step': '0.01'}),
        }
