import hashlib
import zoneinfo

from datetime import timedelta

from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from apps.accounts.roles import barber_required

from .forms import CustomerForm, OrderForm, ProfileForm
from apps.accounts.media_utils import valid_videos
from apps.accounts.models import PortfolioPhoto, PortfolioVideo
from .models import Customer, Debt, Order


def theme_color_for_email(value):
    digest = hashlib.md5(value.encode('utf-8')).hexdigest()
    hue = int(digest[:6], 16) % 360
    return f'hsl({hue}, 82%, 58%)'


def home(request):
    """Umumiy bosh sahifa: Sartarosh yoki Mijoz kabinetini tanlash."""
    from apps.accounts.roles import dashboard_name_for, get_role
    role = get_role(request.user)
    return render(request, 'orders/landing.html', {
        'role': role,
        'dashboard_url_name': dashboard_name_for(role) if role else None,
    })


@barber_required
def barber_dashboard(request):
    toshkent = zoneinfo.ZoneInfo('Asia/Tashkent')
    now = timezone.now().astimezone(toshkent)
    all_orders = Order.objects.filter(owner=request.user)

    # Vaqti o'tgan TASDIQLANGAN zakazlar avtomatik tugatiladi
    all_orders.filter(is_completed=False, status=Order.STATUS_CONFIRMED).filter(
        Q(end_at__lt=now) | Q(end_at__isnull=True, scheduled_at__lt=now)
    ).update(is_completed=True)

    # Yangi (hali tasdiqlanmagan) zakazlar: vaqti o'tib ketgan bo'lsa ham sartarosh qaror qilguncha turadi
    new_orders = all_orders.filter(status=Order.STATUS_NEW, is_completed=False)

    orders = all_orders.filter(status=Order.STATUS_CONFIRMED)

    # Mijoz qidiruvi: faqat tizimga kirgan sartaroshning o'z ma'lumotlari ichida.
    customer_query = request.GET.get('q', '').strip()
    if customer_query:
        orders = orders.filter(customer_name__istartswith=customer_query)

    pending_orders = orders.filter(is_completed=False, scheduled_at__gt=now)
    due_orders = orders.filter(is_completed=False, scheduled_at__lte=now)
    completed_orders = orders.filter(is_completed=True)

    debts = Debt.objects.filter(owner=request.user)
    if customer_query:
        debts = debts.filter(
            Q(customer_name__istartswith=customer_query)
            | Q(phone__icontains=customer_query)
        )
    unpaid_debts = debts.filter(is_paid=False)
    paid_debts = debts.filter(is_paid=True)
    total_unpaid_debt = unpaid_debts.aggregate(total=Sum('amount'))['total'] or 0

    email_or_name = request.user.email or request.user.username
    theme_color = theme_color_for_email(email_or_name)

    return render(request, 'orders/barber_dashboard.html', {
        'profile': request.user.profile,
        'new_orders': new_orders,
        'pending_orders': pending_orders,
        'due_orders': due_orders,
        'completed_orders': completed_orders,
        'now': now,
        'theme_color': theme_color,
        'unpaid_debts': unpaid_debts,
        'paid_debts': paid_debts,
        'total_unpaid_debt': total_unpaid_debt,
        'customer_query': customer_query,
        'found_orders': orders.count(),
        'found_debts': debts.count(),
    })


@barber_required
def add_order(request):
    if request.method == 'POST':
        form = OrderForm(request.POST, owner=request.user)
        if form.is_valid():
            order = form.save(commit=False)
            order.owner = request.user
            order.is_completed = False
            if Order.objects.filter(
                owner=request.user,
                customer_name=order.customer_name,
                barber_name=order.barber_name,
                service=order.service,
                scheduled_at=order.scheduled_at,
            ).exists():
                form.add_error(None, 'Bu zakaz avval qo‘shilgan. Iltimos, qaytadan tekshiring.')
            else:
                order.save()
                return redirect('barber_dashboard')
    else:
        initial_service = request.GET.get('service')
        if initial_service:
            form = OrderForm(initial={'service': initial_service}, owner=request.user)
        else:
            form = OrderForm(owner=request.user)

    return render(request, 'orders/order_form.html', {'form': form})


@barber_required
def order_detail(request, pk):
    order = get_object_or_404(Order, pk=pk, owner=request.user)
    now = timezone.now().astimezone(zoneinfo.ZoneInfo('Asia/Tashkent'))
    return render(request, 'orders/order_detail.html', {'order': order, 'now': now})


@barber_required
def edit_order(request, pk):
    order = get_object_or_404(Order, pk=pk, owner=request.user)
    if request.method == 'POST':
        form = OrderForm(request.POST, instance=order, owner=request.user)
        if form.is_valid():
            form.save()
            return redirect('order_detail', pk=order.pk)
    else:
        form = OrderForm(instance=order, owner=request.user)
    return render(request, 'orders/order_form.html', {'form': form, 'order': order})


@barber_required
def delete_order(request, pk):
    order = get_object_or_404(Order, pk=pk, owner=request.user)
    if request.method == 'POST':
        order.delete()
        return redirect('barber_dashboard')
    return redirect('order_detail', pk=order.pk)


# QARZLAR: har bir foydalanuvchi faqat o'z qarzlarini ko'radi.
from .debt_forms import DebtForm


@barber_required
def add_debt(request):
    if request.method == 'POST':
        form = DebtForm(request.POST)
        if form.is_valid():
            debt = form.save(commit=False)
            debt.owner = request.user
            debt.save()
            return redirect('barber_dashboard')
    else:
        form = DebtForm()
    return render(request, 'orders/debt_form.html', {'form': form})


@barber_required
def debt_detail(request, pk):
    debt = get_object_or_404(Debt, pk=pk, owner=request.user)
    return render(request, 'orders/debt_detail.html', {'debt': debt})


@barber_required
def edit_debt(request, pk):
    debt = get_object_or_404(Debt, pk=pk, owner=request.user)
    if request.method == 'POST':
        form = DebtForm(request.POST, instance=debt)
        if form.is_valid():
            form.save()
            return redirect('debt_detail', pk=debt.pk)
    else:
        form = DebtForm(instance=debt)
    return render(request, 'orders/debt_form.html', {'form': form, 'debt': debt})


@barber_required
def delete_debt(request, pk):
    debt = get_object_or_404(Debt, pk=pk, owner=request.user)
    if request.method == 'POST':
        debt.delete()
    return redirect('barber_dashboard')


@barber_required
def toggle_debt_paid(request, pk):
    debt = get_object_or_404(Debt, pk=pk, owner=request.user)
    if request.method == 'POST':
        debt.is_paid = not debt.is_paid
        debt.save(update_fields=['is_paid'])
    return redirect('debt_detail', pk=debt.pk)


def _safe_next(request):
    nxt = request.POST.get('next', '')
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return nxt
    return 'barber_dashboard'


# ZAKAZNI TASDIQLASH / BEKOR QILISH (mijoz bergan yangi zakazlar)
@barber_required
def confirm_order(request, pk):
    order = get_object_or_404(Order, pk=pk, owner=request.user)
    if request.method == 'POST' and order.status == Order.STATUS_NEW:
        order.status = Order.STATUS_CONFIRMED
        order.save(update_fields=['status'])
        messages.success(request, f'{order.customer_name} zakazi tasdiqlandi.')
    return redirect(_safe_next(request))


@barber_required
def cancel_order(request, pk):
    order = get_object_or_404(Order, pk=pk, owner=request.user)
    if request.method == 'POST' and order.status != Order.STATUS_CANCELLED:
        order.status = Order.STATUS_CANCELLED
        order.save(update_fields=['status'])
        messages.success(request, f'{order.customer_name} zakazi bekor qilindi.')
    return redirect(_safe_next(request))


# MIJOZLAR RO'YXATI: har bir sartarosh faqat o'z mijozlarini ko'radi.
@barber_required
def customers(request):
    q = request.GET.get('q', '').strip()
    items = Customer.objects.filter(owner=request.user)
    if q:
        items = items.filter(Q(name__istartswith=q) | Q(phone__icontains=q))
    rows = []
    for c in items:
        orders = Order.objects.filter(owner=request.user).exclude(status=Order.STATUS_CANCELLED)
        debts = Debt.objects.filter(owner=request.user, is_paid=False)
        if c.phone:
            orders = orders.filter(Q(customer_phone=c.phone) | Q(customer_name__iexact=c.name))
            debts = debts.filter(Q(phone=c.phone) | Q(customer_name__iexact=c.name))
        else:
            orders = orders.filter(customer_name__iexact=c.name)
            debts = debts.filter(customer_name__iexact=c.name)
        rows.append({
            'customer': c,
            'orders_count': orders.count(),
            'debt_sum': debts.aggregate(t=Sum('amount'))['t'] or 0,
        })
    return render(request, 'orders/customers.html', {'rows': rows, 'q': q, 'total': len(rows)})


@barber_required
def add_customer(request):
    form = CustomerForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        c = form.save(commit=False)
        c.owner = request.user
        c.save()
        return redirect('customers')
    return render(request, 'orders/customer_form.html', {'form': form})


@barber_required
def edit_customer(request, pk):
    c = get_object_or_404(Customer, pk=pk, owner=request.user)
    form = CustomerForm(request.POST or None, instance=c)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('customers')
    return render(request, 'orders/customer_form.html', {'form': form, 'customer': c})


@barber_required
def delete_customer(request, pk):
    c = get_object_or_404(Customer, pk=pk, owner=request.user)
    if request.method == 'POST':
        c.delete()
    return redirect('customers')


# STATISTIKA
@barber_required
def statistics(request):
    now = timezone.localtime()
    orders = Order.objects.filter(owner=request.user)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    # Tasdiqlangan zakazlardan vaqti o'tganlari ham "tugatilgan" hisoblanadi
    done = orders.filter(status=Order.STATUS_CONFIRMED).filter(
        Q(is_completed=True) | Q(end_at__lt=now) | Q(end_at__isnull=True, scheduled_at__lt=now)
    )
    totals = {
        'all': orders.exclude(status=Order.STATUS_CANCELLED).count(),
        'done': done.count(),
        'month': done.filter(scheduled_at__gte=month_start).count(),
        'new': orders.filter(status=Order.STATUS_NEW).count(),
        'cancelled': orders.filter(status=Order.STATUS_CANCELLED).count(),
        'customers': Customer.objects.filter(owner=request.user).count(),
    }

    # Xizmatlar bo'yicha
    by_service = list(
        orders.exclude(status=Order.STATUS_CANCELLED)
        .values('service').annotate(n=Count('id')).order_by('-n')[:6]
    )
    top = by_service[0]['n'] if by_service else 1
    for row in by_service:
        row['pct'] = round(row['n'] * 100 / top)

    # Oxirgi 7 kun
    days = []
    for i in range(6, -1, -1):
        d = (now - timedelta(days=i)).date()
        n = orders.exclude(status=Order.STATUS_CANCELLED).filter(scheduled_at__date=d).count()
        days.append({'label': d.strftime('%d.%m'), 'n': n})
    peak = max([d['n'] for d in days] + [1])
    for d in days:
        d['pct'] = round(d['n'] * 100 / peak)

    debts = Debt.objects.filter(owner=request.user)
    debt_unpaid = debts.filter(is_paid=False).aggregate(t=Sum('amount'))['t'] or 0
    debt_paid = debts.filter(is_paid=True).aggregate(t=Sum('amount'))['t'] or 0

    return render(request, 'orders/statistics.html', {
        'totals': totals, 'by_service': by_service, 'days': days,
        'debt_unpaid': debt_unpaid, 'debt_paid': debt_paid,
        'debt_unpaid_count': debts.filter(is_paid=False).count(),
        'debt_paid_count': debts.filter(is_paid=True).count(),
    })


# SARTAROSH PROFILI: mijozlarga ko'rinadigan ism va aloqa ma'lumotlari
@barber_required
def barber_profile(request):
    profile = request.user.profile
    form = ProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == 'POST' and form.is_valid():
        form.save()

        for image in request.FILES.getlist('diploma_images'):
            PortfolioPhoto.objects.create(
                profile=profile,
                kind=PortfolioPhoto.KIND_DIPLOMA,
                image=image,
            )
        for image in request.FILES.getlist('work_images'):
            PortfolioPhoto.objects.create(
                profile=profile,
                kind=PortfolioPhoto.KIND_WORK,
                image=image,
            )
        good, errors = valid_videos(request.FILES.getlist('work_videos'))
        for video in good:
            PortfolioVideo.objects.create(profile=profile, video=video)
        for err in errors:
            messages.warning(request, err)
        messages.success(request, 'Profil saqlandi.')
        return redirect('barber_dashboard')
    diploma_photos = profile.photos.filter(kind=PortfolioPhoto.KIND_DIPLOMA)
    work_photos = profile.photos.filter(kind=PortfolioPhoto.KIND_WORK)
    return render(request, 'orders/barber_profile.html', {
        'form': form,
        'diploma_photos': diploma_photos,
        'work_photos': work_photos,
        'work_videos': profile.videos.all(),
    })


@barber_required
def delete_portfolio_video(request, pk):
    if request.method != 'POST':
        return redirect('barber_profile')
    video = get_object_or_404(PortfolioVideo, pk=pk, profile=request.user.profile)
    video.video.delete(save=False)
    video.delete()
    messages.success(request, 'Video o‘chirildi.')
    return redirect('barber_profile')


@barber_required
def delete_portfolio_photo(request, pk):
    if request.method != 'POST':
        return redirect('barber_profile')
    photo = get_object_or_404(PortfolioPhoto, pk=pk, profile=request.user.profile)
    photo.delete()
    messages.success(request, 'Rasm o‘chirildi.')
    return redirect('barber_profile')
