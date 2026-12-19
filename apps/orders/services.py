"""Xizmatlar ro'yxati va mijoz uchun bo'sh vaqtlarni hisoblash."""
from datetime import datetime, time, timedelta

from django.utils import timezone

from .models import Order

# (nomi, davomiyligi daqiqada, emoji, tavsif) — bosh sahifadagi xizmatlar bilan bir xil
SERVICES = [
    ('Soch olish', 30, '💇', 'Zamonaviy uslubdagi erkaklar soch turmagi.'),
    ('Soqol', 20, '🧔', 'Professional soqol dizayni va parvarishi.'),
    ('VIP Xizmat', 60, '👑', 'Premium mijozlar uchun maxsus xizmatlar.'),
    ('Kompleks Paket', 60, '💎', 'Soch + Soqol + Styling bitta paketda.'),
]
SERVICE_DURATION = {name: minutes for name, minutes, _e, _d in SERVICES}

WORK_START = time(9, 0)
WORK_END = time(20, 0)
SLOT_STEP = 30  # daqiqa
DEFAULT_ORDER_LENGTH = 30  # tugash vaqti kiritilmagan eski zakazlar uchun


def active_orders(barber):
    """Bekor qilinmagan zakazlar vaqtni band qiladi."""
    return Order.objects.filter(owner=barber).exclude(status=Order.STATUS_CANCELLED)


def free_slots(barber, day, duration):
    """`day` (date) kuni uchun sartaroshning bo'sh boshlanish vaqtlari (aware datetime ro'yxati)."""
    tz = timezone.get_current_timezone()
    day_start = timezone.make_aware(datetime.combine(day, time.min), tz)
    day_end = day_start + timedelta(days=1)

    busy = []
    for o in active_orders(barber).filter(scheduled_at__lt=day_end).order_by('scheduled_at'):
        end = o.end_at or (o.scheduled_at + timedelta(minutes=DEFAULT_ORDER_LENGTH))
        if end > day_start:
            busy.append((o.scheduled_at, end))

    now = timezone.now()
    slots = []
    cursor = timezone.make_aware(datetime.combine(day, WORK_START), tz)
    last_start = timezone.make_aware(datetime.combine(day, WORK_END), tz) - timedelta(minutes=duration)
    while cursor <= last_start:
        end = cursor + timedelta(minutes=duration)
        if cursor > now and not any(cursor < b_end and end > b_start for b_start, b_end in busy):
            slots.append(cursor)
        cursor += timedelta(minutes=SLOT_STEP)
    return slots


def is_slot_free(barber, start, duration):
    return start in free_slots(barber, timezone.localtime(start).date(), duration)
