from django import forms
from django.db.models import Q

from apps.accounts.models import Profile

from .models import Customer, Order

DT_FORMAT = '%Y-%m-%dT%H:%M'


class OrderForm(forms.ModelForm):
    scheduled_at = forms.DateTimeField(
        label='Boshlanish vaqti',
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}, format=DT_FORMAT),
        input_formats=[DT_FORMAT],
    )
    end_at = forms.DateTimeField(
        label='Tugash vaqti',
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}, format=DT_FORMAT),
        input_formats=[DT_FORMAT],
    )

    class Meta:
        model = Order
        fields = ['customer_name', 'barber_name', 'service', 'scheduled_at', 'end_at']
        labels = {
            'customer_name': 'Mijoz ismi',
            'barber_name': 'Sartarosh ismi',
            'service': 'Xizmat turi',
        }
        widgets = {
            'customer_name': forms.TextInput(attrs={'placeholder': 'Mijoz ismi', 'class': 'form-control'}),
            'barber_name': forms.TextInput(attrs={'placeholder': 'Sartarosh ismi', 'class': 'form-control'}),
            'service': forms.TextInput(attrs={'placeholder': 'Xizmat nomi', 'class': 'form-control'}),
        }

    def __init__(self, *args, owner=None, **kwargs):
        self.owner = owner
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get('scheduled_at')
        end = cleaned.get('end_at')
        if not start or not end:
            return cleaned
        if end <= start:
            self.add_error('end_at', 'Tugash vaqti boshlanish vaqtidan keyin bo‘lishi kerak.')
            return cleaned
        if self.owner is not None:
            # Vaqt oralig'i kesishadigan boshqa zakazlar (eski, tugash vaqtisiz zakazlar faqat boshlanish vaqti bo'yicha tekshiriladi)
            clash = Order.objects.filter(owner=self.owner).exclude(status=Order.STATUS_CANCELLED).filter(
                Q(end_at__isnull=False, scheduled_at__lt=end, end_at__gt=start)
                | Q(end_at__isnull=True, scheduled_at__gte=start, scheduled_at__lt=end)
            )
            if self.instance.pk:
                clash = clash.exclude(pk=self.instance.pk)
            other = clash.order_by('scheduled_at').first()
            if other:
                from django.utils import timezone
                s = timezone.localtime(other.scheduled_at).strftime('%H:%M')
                e = timezone.localtime(other.end_at).strftime('%H:%M') if other.end_at else None
                span = f'{s}–{e}' if e else s
                raise forms.ValidationError(
                    f'Bu vaqtda boshqa zakaz bor: {other.customer_name} ({span}). Boshqa vaqt tanlang.'
                )
        return cleaned


class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ['name', 'phone', 'note']
        labels = {'name': 'Mijoz ismi', 'phone': 'Telefon raqami', 'note': 'Izoh'}
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'Mijoz ismi', 'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'placeholder': '+998 ...', 'class': 'form-control'}),
            'note': forms.Textarea(attrs={'placeholder': 'Masalan: qaysi soch turmagini yaxshi ko‘radi', 'rows': 3, 'class': 'form-control'}),
        }


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['photo', 'full_name', 'shop_name', 'phone', 'address', 'latitude', 'longitude', 'experience_years', 'bio', 'diplomas']
        labels = {
            'photo': 'Profil rasmi',
            'full_name': 'Ism va familiya',
            'shop_name': 'Sartaroshxona nomi',
            'phone': 'Telefon raqami',
            'address': 'Manzil',
            'experience_years': 'Ish tajribasi (yil)',
            'bio': 'O‘zingiz haqingizda',
            'diplomas': 'Diplom va sertifikatlar',
        }
        widgets = {
            'photo': forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'full_name': forms.TextInput(attrs={'placeholder': 'Masalan: Alibek Madaliyev', 'class': 'form-control'}),
            'shop_name': forms.TextInput(attrs={'placeholder': 'Masalan: Sarta Barber', 'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'placeholder': '+998 ...', 'class': 'form-control'}),
            'address': forms.TextInput(attrs={'placeholder': 'Shahar, ko‘cha', 'class': 'form-control'}),
            'latitude': forms.HiddenInput(attrs={'id': 'id_latitude'}),
            'longitude': forms.HiddenInput(attrs={'id': 'id_longitude'}),
            'experience_years': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'max': 80}),
            'bio': forms.Textarea(attrs={'placeholder': 'Mutaxassisligingiz, yo‘nalishingiz va tajribangiz...', 'rows': 4, 'class': 'form-control'}),
            'diplomas': forms.Textarea(attrs={'placeholder': 'Har bir diplom yoki sertifikatni yangi qatordan yozing', 'rows': 4, 'class': 'form-control'}),
        }

    def clean(self):
        data = super().clean()
        lat, lng = data.get('latitude'), data.get('longitude')
        if (lat is None) != (lng is None):
            raise forms.ValidationError('Joylashuvni xaritadan qaytadan tanlang.')
        if lat is not None and not (-90 <= lat <= 90 and -180 <= lng <= 180):
            raise forms.ValidationError('Joylashuv noto‘g‘ri. Xaritadan qaytadan tanlang.')
        return data

    def clean_full_name(self):
        name = self.cleaned_data['full_name'].strip()
        if not name:
            raise forms.ValidationError('Ism va familiyangizni kiriting.')
        return name
