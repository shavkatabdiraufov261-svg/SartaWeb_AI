from django.conf import settings
from django.shortcuts import redirect

from .access import has_access
from apps.accounts.roles import get_role
from apps.accounts.models import Profile

# Obunasiz ham ochiq turadigan manzillar
EXEMPT_PREFIXES = ('/admin/', '/accounts/', '/obuna/', '/static/', '/media/')
EXEMPT_EXACT = {'/', '/sw.js', '/manifest.webmanifest', '/offline/', '/ilova/', '/favicon.ico'}


class SubscriptionRequiredMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if (
            getattr(settings, 'SUBSCRIPTION_ENFORCED', True)
            and request.user.is_authenticated
            and path not in EXEMPT_EXACT
            and not path.startswith(EXEMPT_PREFIXES)
            # Mijozlar obuna to'lamasdan barcha xizmatlardan foydalanadi.
            and get_role(request.user) != Profile.ROLE_CLIENT
            and not has_access(request.user)
        ):
            return redirect('subscribe')
        return self.get_response(request)
