"""Rollar: har bir foydalanuvchi yo Sartarosh, yo Mijoz. Kabinetlar bir-biridan ajratilgan."""
from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse

from .models import Profile


def get_role(user):
    if not user.is_authenticated:
        return None
    profile = Profile.objects.filter(user=user).first()
    return profile.role if profile else None


def dashboard_name_for(role):
    return 'barber_dashboard' if role == Profile.ROLE_BARBER else 'client_dashboard'


def role_required(role, login_name):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect(f"{reverse(login_name)}?next={request.get_full_path()}")
            current = get_role(request.user)
            if current is None:
                # Rol hali tanlanmagan (masalan, Google orqali kirgan) — shu kabinet roli beriladi.
                Profile.objects.create(user=request.user, role=role)
            elif current != role:
                messages.error(request, 'Bu sahifa boshqa turdagi hisob uchun.')
                return redirect(dashboard_name_for(current))
            return view(request, *args, **kwargs)
        return wrapper
    return decorator


def barber_required(view):
    return role_required(Profile.ROLE_BARBER, 'barber_login')(view)


def client_required(view):
    return role_required(Profile.ROLE_CLIENT, 'client_login')(view)
