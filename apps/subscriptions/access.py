"""Kim sayt bilan ishlash uchun obuna to'lashi kerakligini aniqlaydi."""
from django.conf import settings
from django.utils import timezone


def _is_free_account(user):
    """Obuna so'ralmaydigan hisoblar: superuser va FREE_EMAILS dagi tasdiqlangan email egasi."""
    if user.is_superuser:
        return True
    email = (user.email or '').strip().lower()
    if not email or email not in settings.SUBSCRIPTION_FREE_EMAILS:
        return False
    # Xavfsizlik: email faqat yozib qo'yilgani yetarli emas — Google orqali kirgan yoki tasdiqlangan bo'lishi kerak.
    # (Aks holda boshqa odam shu email bilan ro'yxatdan o'tib, tekin kirib olardi.)
    if user.socialaccount_set.filter(provider='google').exists():
        return True
    return user.emailaddress_set.filter(email__iexact=email, verified=True).exists()


def has_access(user):
    if not user.is_authenticated:
        return True  # kirmagan foydalanuvchi uchun bu middleware ishlamaydi
    if _is_free_account(user):
        return True
    sub = getattr(user, 'subscription', None)
    return bool(sub and sub.paid_until > timezone.now())
