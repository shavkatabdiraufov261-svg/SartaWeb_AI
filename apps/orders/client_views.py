"""Mijoz kabineti: sartaroshxonalarni ko'rish, bo'sh vaqt tanlash, zakaz berish, o'z zakazlari."""
from datetime import date as date_cls, datetime, timedelta

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Profile
from apps.accounts.roles import client_required
from apps.reviews.services import ranked, review_context

from .models import Customer, Order
from .services import SERVICE_DURATION, SERVICES, free_slots, is_slot_free


@client_required
def client_dashboard(request):
    now = timezone.now()
    q = request.GET.get('q', '').strip()
    # Faqat ism-familiyasini kiritgan sartaroshlar ko'rinadi (email hech qachon ko'rsatilmaydi)
    shops = Profile.objects.filter(role=Profile.ROLE_BARBER).exclude(full_name='')
    if q:
        shops = shops.filter(Q(shop_name__icontains=q) | Q(full_name__icontains=q) | Q(address__icontains=q))
    # Yulduzchasi ko'p va izohi yaxshi sartaroshlar birinchi ko'rsatiladi
    shops = ranked(shops)

    my_orders = Order.objects.filter(client=request.user).order_by('-scheduled_at')
    upcoming = [o for o in my_orders if o.status != Order.STATUS_CANCELLED and o.scheduled_at > now]
    past = [o for o in my_orders if o not in upcoming]
    upcoming.sort(key=lambda o: o.scheduled_at)

    map_shops = [
        {'id': sh.pk, 'name': sh.display_shop, 'person': sh.display_name, 'address': sh.address,
         'lat': sh.latitude, 'lng': sh.longitude, 'url': reverse('shop_detail', args=[sh.pk])}
        for sh in shops if sh.has_location
    ]
    return render(request, 'orders/client_dashboard.html', {
        'shops': shops, 'q': q, 'map_shops': map_shops,
        'upcoming': upcoming, 'past': past, 'now': now,
        'profile': request.user.profile,
    })


@client_required
def shop_detail(request, shop_id):
    shop = get_object_or_404(Profile, pk=shop_id, role=Profile.ROLE_BARBER)
    diploma_photos = shop.photos.filter(kind='diploma')
    work_photos = shop.photos.filter(kind='work')
    diploma_list = [line.strip() for line in shop.diplomas.splitlines() if line.strip()]
    return render(request, 'orders/shop_detail.html', {
        'shop': shop,
        'diploma_photos': diploma_photos,
        'work_photos': work_photos,
        'diploma_list': diploma_list,
        'work_videos': shop.videos.all(),
        **review_context(shop, request.user),
    })


def _parse_day(value):
    try:
        return datetime.strptime(value, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return None


@client_required
def book_shop(request, shop_id):
    shop = get_object_or_404(Profile, pk=shop_id, role=Profile.ROLE_BARBER)
    profile = request.user.profile
    today = timezone.localdate()
    ctx = {
        'shop': shop, 'services': SERVICES, 'today': today.isoformat(),
        'max_day': (today + timedelta(days=60)).isoformat(),
        'name': profile.full_name, 'phone': profile.phone,
    }

    if request.method == 'POST':
        service = request.POST.get('service', '')
        day = _parse_day(request.POST.get('date'))
        time_value = request.POST.get('time', '')
        name = request.POST.get('name', '').strip()
        phone = request.POST.get('phone', '').strip()
        confirm = request.POST.get('confirm') == '1'
        ctx.update(service=service, date=request.POST.get('date', ''), time=time_value, name=name, phone=phone)

        error = None
        start = None
        if service not in SERVICE_DURATION:
            error = 'Xizmat turini tanlang.'
        elif day is None or day < today:
            error = 'Sanani to‘g‘ri tanlang.'
        elif not name or not phone:
            error = 'Ismingiz va telefon raqamingizni kiriting.'
        else:
            try:
                start = timezone.make_aware(datetime.combine(day, datetime.strptime(time_value, '%H:%M').time()))
            except ValueError:
                error = 'Bo‘sh vaqtni tanlang.'
        duration = SERVICE_DURATION.get(service, 30)
        if not error and not is_slot_free(shop.user, start, duration):
            error = 'Afsuski, bu vaqt band bo‘lib qoldi. Boshqa vaqtni tanlang.'

        if error:
            messages.error(request, error)
            return _render_pick(request, ctx, shop, service, day)

        if not confirm:
            ctx.update(start=start, end=start + timedelta(minutes=duration), duration=duration)
            return render(request, 'orders/book_confirm.html', ctx)

        end = start + timedelta(minutes=duration)
        Order.objects.create(
            owner=shop.user, client=request.user, customer_name=name, customer_phone=phone,
            barber_name=shop.full_name or shop.display_shop, service=service,
            scheduled_at=start, end_at=end, status=Order.STATUS_NEW,
        )
        # Sartaroshning mijozlar ro'yxatiga qo'shiladi (telefon bo'yicha takrorlanmaydi)
        existing = Customer.objects.filter(owner=shop.user, phone=phone).first()
        if not existing:
            Customer.objects.create(owner=shop.user, name=name, phone=phone)
        messages.success(request, 'Zakazingiz yuborildi. Sartarosh tasdiqlagach, holati “Tasdiqlandi” bo‘ladi.')
        return redirect('client_dashboard')

    service = request.GET.get('service', '')
    day = _parse_day(request.GET.get('date'))
    ctx.update(service=service, date=request.GET.get('date', ''))
    return _render_pick(request, ctx, shop, service, day)


def _render_pick(request, ctx, shop, service, day):
    ctx['slots'] = []
    ctx['slots_loaded'] = False
    if service in SERVICE_DURATION and day and day >= timezone.localdate():
        ctx['slots'] = [timezone.localtime(s) for s in free_slots(shop.user, day, SERVICE_DURATION[service])]
        ctx['slots_loaded'] = True
    return render(request, 'orders/book.html', ctx)
