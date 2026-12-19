from django.conf import settings


def google_login(request):
    """Google tugmasi faqat Google kalitlari (Client ID va Secret) kiritilgan bo'lsa ko'rinadi."""
    app = settings.SOCIALACCOUNT_PROVIDERS.get('google', {}).get('APP', {})
    return {'google_enabled': bool(app.get('client_id') and app.get('secret'))}
