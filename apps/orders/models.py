from django.contrib.auth import get_user_model
from django.db import models


User = get_user_model()


class Order(models.Model):
    STATUS_NEW = 'new'
    STATUS_CONFIRMED = 'confirmed'
    STATUS_CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (STATUS_NEW, 'Yangi (tasdiq kutilmoqda)'),
        (STATUS_CONFIRMED, 'Tasdiqlangan'),
        (STATUS_CANCELLED, 'Bekor qilingan'),
    ]

    owner = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='orders')
    customer_name = models.CharField(max_length=255)
    barber_name = models.CharField(max_length=255)
    service = models.CharField(max_length=255)
    scheduled_at = models.DateTimeField()
    end_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_completed = models.BooleanField(default=False)
    # Mijoz sayt orqali bergan zakaz: client + telefon + status 'new' bo'ladi.
    client = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='client_orders')
    customer_phone = models.CharField(max_length=30, blank=True)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=STATUS_CONFIRMED)

    class Meta:
        ordering = ['scheduled_at']

    def __str__(self):
        return f"{self.customer_name} - {self.service} @ {self.scheduled_at:%Y-%m-%d %H:%M}"


class Debt(models.Model):
    owner = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='debts'
    )
    customer_name = models.CharField(max_length=255, verbose_name='Mijoz ismi')
    phone = models.CharField(max_length=30, blank=True, verbose_name='Telefon raqami')
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='Qarz summasi')
    description = models.TextField(blank=True, verbose_name='Izoh')
    due_date = models.DateField(null=True, blank=True, verbose_name='Qaytarish sanasi')
    created_at = models.DateTimeField(auto_now_add=True)
    is_paid = models.BooleanField(default=False, verbose_name='To‘langan')

    class Meta:
        ordering = ['is_paid', '-created_at']

    def __str__(self):
        return f'{self.customer_name} — {self.amount}'


class Customer(models.Model):
    """Sartaroshning mijozlar ro'yxati (har bir sartarosh faqat o'zinikini ko'radi)."""
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='customers')
    name = models.CharField(max_length=255, verbose_name='Mijoz ismi')
    phone = models.CharField(max_length=30, blank=True, verbose_name='Telefon raqami')
    note = models.TextField(blank=True, verbose_name='Izoh')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name
