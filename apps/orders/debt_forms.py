from django import forms
from .models import Debt


class DebtForm(forms.ModelForm):
    due_date = forms.DateField(
        label='Qaytarish sanasi',
        required=False,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}, format='%Y-%m-%d'),
        input_formats=['%Y-%m-%d'],
    )

    class Meta:
        model = Debt
        fields = ['customer_name', 'phone', 'amount', 'description', 'due_date']
        widgets = {
            'customer_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Mijoz ismi'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+998 ...'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Masalan: 150000', 'min': '0.01', 'step': '0.01'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'placeholder': 'Qarz nima uchun berildi?', 'rows': 3}),
        }
        labels = {
            'customer_name': 'Mijoz ismi',
            'phone': 'Telefon raqami',
            'amount': 'Qarz summasi (so‘m)',
            'description': 'Izoh',
            'due_date': 'Qaytarish sanasi',
        }

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if amount <= 0:
            raise forms.ValidationError('Qarz summasi noldan katta bo‘lishi kerak.')
        return amount
