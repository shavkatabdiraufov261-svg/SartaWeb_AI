from datetime import timedelta

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.utils import timezone


def get_private_storage():
    """Cheklar /media/ ichida emas, alohida yopiq papkada saqlanadi (hamma ko'ra olmaydi)."""
    return FileSystemStorage(location=settings.BASE_DIR / 'private_media')


class Subscription(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='subscription', verbose_name='Foydalanuvchi')
    paid_until = models.DateTimeField(verbose_name='Obuna tugash vaqti')

    class Meta:
        verbose_name = 'Obuna'
        verbose_name_plural = 'Obunalar'

    @property
    def is_active(self):
        return self.paid_until > timezone.now()

    def __str__(self):
        return f'{self.user} — {timezone.localtime(self.paid_until):%d.%m.%Y}gacha'


class Payment(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Tekshirilmoqda'),
        (STATUS_APPROVED, 'Tasdiqlangan'),
        (STATUS_REJECTED, 'Rad etilgan'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name='payments', verbose_name='Foydalanuvchi')
    screenshot = models.ImageField(upload_to='cheklar/%Y/%m/', storage=get_private_storage,
                                   verbose_name='Chek rasmi')
    amount = models.PositiveIntegerField(verbose_name="Summa (so'm)")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_PENDING,
                              verbose_name='Holati')
    note = models.CharField(max_length=200, blank=True, verbose_name='Izoh')
    telegram_sent = models.BooleanField(default=False, verbose_name='Telegramga yuborildi')
    telegram_report = models.TextField(blank=True, verbose_name='Telegram hisoboti (har bir hisob uchun)')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Yuborilgan vaqt')
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name='Ko‘rib chiqilgan vaqt')

    class Meta:
        ordering = ['-created_at']
        verbose_name = "To'lov cheki"
        verbose_name_plural = "To'lov cheklari"

    def __str__(self):
        return f'#{self.pk} {self.user} — {self.get_status_display()}'

    def approve(self, days=None):
        """Chekni tasdiqlaydi va obunani `days` kunga uzaytiradi. Ikki marta bosilsa ham bir marta ishlaydi."""
        if self.status == self.STATUS_APPROVED:
            return False
        days = days or settings.SUBSCRIPTION_DAYS
        now = timezone.now()
        sub, _ = Subscription.objects.get_or_create(user=self.user, defaults={'paid_until': now})
        sub.paid_until = max(sub.paid_until, now) + timedelta(days=days)
        sub.save()
        self.status = self.STATUS_APPROVED
        self.reviewed_at = now
        self.save(update_fields=['status', 'reviewed_at'])
        return True

    def reject(self, note=''):
        if self.status == self.STATUS_APPROVED:
            return False
        self.status = self.STATUS_REJECTED
        self.note = note or self.note
        self.reviewed_at = timezone.now()
        self.save(update_fields=['status', 'note', 'reviewed_at'])
        return True
