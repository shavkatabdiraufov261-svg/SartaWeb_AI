"""Telegram bot orqali chek rasmini egalariga yuboradi. Har bir hisob uchun natija alohida qayd etiladi."""
import logging

import requests
from django.conf import settings

log = logging.getLogger(__name__)
API = 'https://api.telegram.org/bot{token}/{method}'


def _call(method, data, file_field=None, file_obj=None):
    """Telegram API ga bitta so'rov. (ok, izoh) qaytaradi."""
    url = API.format(token=settings.TELEGRAM_BOT_TOKEN, method=method)
    files = None
    if file_obj is not None:
        file_obj.seek(0)
        files = {file_field: (file_obj.name.rsplit('/', 1)[-1], file_obj.read())}
    resp = requests.post(url, data=data, files=files, timeout=15)
    if resp.ok:
        return True, ''
    try:
        reason = resp.json().get('description') or f'HTTP {resp.status_code}'
    except Exception:
        reason = f'HTTP {resp.status_code}'
    return False, reason


def _explain(reason):
    r = reason.lower()
    if "can't initiate" in r or 'blocked by the user' in r or 'forbidden' in r:
        return f"{reason} → bu odam botga /start yozmagan (yoki botni bloklagan)"
    if 'chat not found' in r:
        return f"{reason} → chat ID noto'g'ri yoki odam botga /start yozmagan"
    if 'unauthorized' in r or 'not found' in r and 'bot' in r:
        return f"{reason} → bot tokeni noto'g'ri"
    return reason


def send_to_chat(chat_id, caption, payment=None):
    """Bitta hisobga yuboradi (rasm bo'lsa — rasm, bo'lmasa — matn). (ok, izoh) qaytaradi."""
    last = ''
    for attempt in range(2):  # vaqtinchalik xatoda yana bir urinish
        try:
            if payment is None:
                ok, last = _call('sendMessage', {'chat_id': chat_id, 'text': caption})
            else:
                data = {'chat_id': chat_id, 'caption': caption[:1000]}
                with payment.screenshot.open('rb') as f:
                    ok, last = _call('sendPhoto', data, 'photo', f)
                    if not ok:  # rasm turi sendPhoto'ga to'g'ri kelmasa — fayl sifatida yuboramiz
                        ok, last = _call('sendDocument', data, 'document', f)
            if ok:
                return True, ''
            if not last.startswith('HTTP 5'):
                break  # doimiy xato (masalan, /start yozilmagan) — qayta urinish befoyda
        except Exception as e:
            log.exception('Telegram chat_id=%s ga yuborishda xato', chat_id)
            last = f'ulanish xatosi: {e.__class__.__name__}'
    return False, _explain(last)


def send_payment(payment, caption):
    """Chekni barcha TELEGRAM_CHAT_IDS ga yuboradi. (hech bo'lmasa bittasiga yetdimi, hisobot matni) qaytaradi."""
    if not settings.TELEGRAM_BOT_TOKEN or not settings.TELEGRAM_CHAT_IDS:
        log.warning("Telegram sozlanmagan: TELEGRAM_BOT_TOKEN yoki TELEGRAM_CHAT_IDS yo'q")
        return False, "Telegram sozlanmagan: serverdagi WSGI faylda TELEGRAM_BOT_TOKEN yo'q"
    lines, delivered = [], False
    for chat_id in settings.TELEGRAM_CHAT_IDS:
        ok, reason = send_to_chat(chat_id, caption, payment)
        delivered = delivered or ok
        lines.append(f'{chat_id}: ✅ yuborildi' if ok else f'{chat_id}: ❌ {reason}')
        if not ok:
            log.warning('Telegram chat_id=%s ga yuborilmadi: %s', chat_id, reason)
    return delivered, '\n'.join(lines)
