from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import get_role

from .access import has_access
from .forms import PaymentForm
from .models import Payment
from . import telegram


def _fmt(n):
    return f'{n:,}'.replace(',', ' ')


def _card(number):
    digits = ''.join(ch for ch in str(number) if ch.isdigit())
    return ' '.join(digits[i:i + 4] for i in range(0, len(digits), 4))


def _caption(request, payment):
    user = request.user
    role = {'barber': 'Sartarosh', 'client': 'Mijoz'}.get(get_role(user), 'Noma\'lum')
    name = getattr(getattr(user, 'profile', None), 'full_name', '') or user.get_username()
    link = request.build_absolute_uri(reverse('admin:subscriptions_payment_change', args=[payment.pk]))
    return (
        "💳 Yangi to'lov cheki\n\n"
        f'👤 {name} ({role})\n'
        f'📧 {user.email or "—"}\n'
        f"💰 {_fmt(payment.amount)} so'm\n"
        f'🕒 {timezone.localtime(payment.created_at):%d.%m.%Y %H:%M}\n\n'
        f'✅ Tasdiqlash uchun:\n{link}'
    )


@login_required
def subscribe(request):
    user = request.user
    active = has_access(user)
    sub = getattr(user, 'subscription', None)
    last = user.payments.first()
    pending = last if last and last.status == Payment.STATUS_PENDING else None

    if request.method == 'POST':
        if pending:
            messages.info(request, 'Oldingi chekingiz hali tekshirilmoqda. Iltimos, kuting.')
            return redirect('subscribe')
        form = PaymentForm(request.POST, request.FILES)
        if form.is_valid():
            payment = Payment.objects.create(
                user=user, screenshot=form.cleaned_data['screenshot'], amount=settings.SUBSCRIPTION_PRICE,
            )
            payment.telegram_sent, payment.telegram_report = telegram.send_payment(payment, _caption(request, payment))
            payment.save(update_fields=['telegram_sent', 'telegram_report'])
            messages.success(request, "Chek yuborildi! Tekshirilgach, obunangiz faollashadi.")
            return redirect('subscribe')
    else:
        form = PaymentForm()

    return render(request, 'subscriptions/subscribe.html', {
        'form': form,
        'price': _fmt(settings.SUBSCRIPTION_PRICE),
        'card': _card(settings.SUBSCRIPTION_CARD_NUMBER),
        'days': settings.SUBSCRIPTION_DAYS,
        'active': active,
        'paid_until': sub.paid_until if sub else None,
        'pending': pending,
        'rejected': last if last and last.status == Payment.STATUS_REJECTED else None,
    })


@staff_member_required
def telegram_test(request):
    """Admin uchun: bot har bir hisobga xabar yubora olishini tekshiradi va natijani ko'rsatadi."""
    results = []
    if not settings.TELEGRAM_BOT_TOKEN:
        results.append(('—', False, "TELEGRAM_BOT_TOKEN WSGI faylda yozilmagan"))
    else:
        for chat_id in settings.TELEGRAM_CHAT_IDS:
            ok, reason = telegram.send_to_chat(chat_id, '✅ SartaWeb: Telegram ulanishi ishlayapti. Cheklar shu yerga keladi.')
            results.append((chat_id, ok, reason))
    return render(request, 'subscriptions/telegram_test.html', {'results': results})


@staff_member_required
def receipt_image(request, pk):
    """Chek rasmini faqat admin (staff) ko'ra oladi."""
    payment = get_object_or_404(Payment, pk=pk)
    try:
        return FileResponse(payment.screenshot.open('rb'))
    except FileNotFoundError:
        raise Http404
