from django.contrib import admin, messages
from django.urls import reverse
from django.utils.html import format_html

from . import telegram
from .models import Payment, Subscription


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'amount', 'status', 'telegram_sent', 'created_at')
    list_filter = ('status',)
    search_fields = ('user__email', 'user__username')
    readonly_fields = ('user', 'amount', 'status', 'telegram_sent', 'telegram_report', 'created_at', 'reviewed_at', 'chek')
    fields = ('chek', 'user', 'amount', 'status', 'note', 'telegram_sent', 'telegram_report', 'created_at', 'reviewed_at')
    actions = ['tasdiqlash', 'rad_etish', 'qayta_yuborish']

    def has_add_permission(self, request):
        return False

    @admin.display(description='Chek')
    def chek(self, obj):
        if not obj.pk:
            return '—'
        url = reverse('receipt_image', args=[obj.pk])
        return format_html('<a href="{0}" target="_blank"><img src="{0}" style="max-width:420px;border-radius:8px"></a>', url)

    @admin.action(description='✅ Tasdiqlash (obunani 30 kunga uzaytirish)')
    def tasdiqlash(self, request, queryset):
        n = sum(1 for p in queryset if p.approve())
        self.message_user(request, f'{n} ta chek tasdiqlandi, obuna faollashtirildi.', messages.SUCCESS)

    @admin.action(description='📨 Telegramga qayta yuborish (ikkala hisobga)')
    def qayta_yuborish(self, request, queryset):
        from .views import _caption
        for p in queryset:
            class _R:  # _caption uchun request.user o'rniga chek egasi kerak
                user = p.user
                build_absolute_uri = staticmethod(request.build_absolute_uri)
            p.telegram_sent, p.telegram_report = telegram.send_payment(p, _caption(_R, p))
            p.save(update_fields=['telegram_sent', 'telegram_report'])
            self.message_user(request, f'#{p.pk}:\n{p.telegram_report}',
                              messages.SUCCESS if p.telegram_sent else messages.ERROR)

    @admin.action(description='❌ Rad etish')
    def rad_etish(self, request, queryset):
        n = sum(1 for p in queryset if p.reject('Chek tasdiqlanmadi'))
        self.message_user(request, f'{n} ta chek rad etildi.', messages.WARNING)


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('user', 'paid_until')
    search_fields = ('user__email',)
