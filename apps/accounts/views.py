from django.contrib import messages
from django.contrib.auth import login, logout
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from apps.accounts.media_utils import valid_videos
from apps.accounts.models import PortfolioPhoto, PortfolioVideo

from .forms import BarberRegisterForm, ClientRegisterForm, LoginForm
from .models import Profile
from .roles import dashboard_name_for, get_role

ROLE_PAGES = {
    Profile.ROLE_BARBER: {
        'title': 'Sartarosh', 'login': 'barber_login', 'register': 'barber_register',
        'form': BarberRegisterForm, 'other_login': 'client_login', 'other_title': 'Mijoz',
    },
    Profile.ROLE_CLIENT: {
        'title': 'Mijoz', 'login': 'client_login', 'register': 'client_register',
        'form': ClientRegisterForm, 'other_login': 'barber_login', 'other_title': 'Sartarosh',
    },
}


def _safe_next(request):
    nxt = request.POST.get('next') or request.GET.get('next') or ''
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return nxt
    return ''


def _go_after_auth(request, role):
    return redirect(_safe_next(request) or dashboard_name_for(role))


def _login(request, role):
    cfg = ROLE_PAGES[role]
    if request.user.is_authenticated and get_role(request.user) == role:
        return redirect(dashboard_name_for(role))
    next_url = _safe_next(request)
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            user = form.get_user()
            current = get_role(user)
            if current is None:
                Profile.objects.create(user=user, role=role)
            elif current != role:
                form.add_error(None, f"Bu hisob {ROLE_PAGES[current]['title'].lower()} hisobi. "
                                     f"“{ROLE_PAGES[current]['title']}” kirishidan foydalaning.")
            if not form.errors:
                login(request, user)
                return _go_after_auth(request, role)
    else:
        form = LoginForm()
    return render(request, 'accounts/login.html', {
        'form': form, 'next': next_url, 'role': role, 'role_title': cfg['title'],
        'register_url': reverse(cfg['register']), 'other_url': reverse(cfg['other_login']),
        'other_title': cfg['other_title'],
        'google_next': reverse('set_role', args=[role]),
    })


def _register(request, role):
    cfg = ROLE_PAGES[role]
    next_url = _safe_next(request)
    if request.method == 'POST':
        form = cfg['form'](request.POST, request.FILES)
        if form.is_valid():
            user = form.save()
            if role == Profile.ROLE_BARBER:
                for image in request.FILES.getlist('diploma_images'):
                    PortfolioPhoto.objects.create(
                        profile=user.profile,
                        kind=PortfolioPhoto.KIND_DIPLOMA,
                        image=image,
                    )
                for image in request.FILES.getlist('work_images'):
                    PortfolioPhoto.objects.create(
                        profile=user.profile,
                        kind=PortfolioPhoto.KIND_WORK,
                        image=image,
                    )
                good, errors = valid_videos(request.FILES.getlist('work_videos'))
                for video in good:
                    PortfolioVideo.objects.create(profile=user.profile, video=video)
                for err in errors:
                    messages.warning(request, err)
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            return _go_after_auth(request, role)
    else:
        form = cfg['form']()
    return render(request, 'accounts/register.html', {
        'form': form, 'next': next_url, 'role': role, 'role_title': cfg['title'],
        'extra_fields': [form[n] for n in form.extra_order],
        'login_url': reverse(cfg['login']),
        'google_next': reverse('set_role', args=[role]),
    })


def barber_login(request):
    return _login(request, Profile.ROLE_BARBER)


def client_login(request):
    return _login(request, Profile.ROLE_CLIENT)


def barber_register(request):
    return _register(request, Profile.ROLE_BARBER)


def client_register(request):
    return _register(request, Profile.ROLE_CLIENT)


def role_chooser(request):
    """Eski /login/ va /register/ manzillari: bosh sahifadagi rol tanlashga olib boradi."""
    if request.user.is_authenticated:
        return redirect('role_redirect')
    return redirect(reverse('home') + '#kirish')


def role_redirect(request):
    """Kirgan foydalanuvchini o'z kabinetiga yuboradi."""
    if not request.user.is_authenticated:
        return redirect(reverse('home') + '#kirish')
    role = get_role(request.user)
    if role is None:
        return redirect(reverse('home') + '#kirish')
    return redirect(dashboard_name_for(role))


def set_role(request, role):
    """Google orqali kirgandan keyin: shu kirish sahifasining roli beriladi (yoki mos kelmasa rad etiladi)."""
    if role not in ROLE_PAGES:
        return redirect('home')
    if not request.user.is_authenticated:
        return redirect(ROLE_PAGES[role]['login'])
    current = get_role(request.user)
    if current is None:
        Profile.objects.create(user=request.user, role=role)
        return redirect(dashboard_name_for(role))
    if current != role:
        messages.error(request, f"Bu hisob {ROLE_PAGES[current]['title'].lower()} sifatida ro‘yxatdan o‘tgan.")
    return redirect(dashboard_name_for(current))


def logout_view(request):
    logout(request)
    return redirect('home')
