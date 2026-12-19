"""Anthropic (Claude) API bilan ishlash: rasmni tayyorlash va so'rov yuborish."""
import base64
import io
import logging

import requests
from django.conf import settings
from PIL import Image, ImageOps

log = logging.getLogger(__name__)

API_URL = 'https://api.anthropic.com/v1/messages'
API_VERSION = '2023-06-01'
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_SIDE = 1024


class AIError(Exception):
    """Mijozga ko'rsatish mumkin bo'lgan xato matni bilan."""


def prepare_image(uploaded):
    """Yuklangan rasmni kichraytirib, JPEG/base64 ko'rinishiga keltiradi (diskka saqlanmaydi)."""
    if uploaded.size > MAX_UPLOAD_BYTES:
        raise AIError('Rasm hajmi 8 MB dan oshmasligi kerak.')
    try:
        img = Image.open(uploaded)
        img = ImageOps.exif_transpose(img).convert('RGB')
        img.thumbnail((MAX_SIDE, MAX_SIDE))
        buf = io.BytesIO()
        img.save(buf, format='JPEG', quality=85)
    except Exception:
        raise AIError('Rasmni o‘qib bo‘lmadi. JPG yoki PNG rasm yuklang.')
    return base64.b64encode(buf.getvalue()).decode('ascii')


def normalize_history(history):
    """Brauzerdan kelgan tarixni tozalaydi: faqat user/assistant, navbatma-navbat, user dan boshlanadi."""
    cleaned = []
    for item in history if isinstance(history, list) else []:
        if not isinstance(item, dict):
            continue
        role, text = item.get('role'), item.get('content')
        if role not in ('user', 'assistant') or not isinstance(text, str) or not text.strip():
            continue
        text = text[:3000]
        if cleaned and cleaned[-1]['role'] == role:
            cleaned[-1]['content'] += '\n' + text
        else:
            cleaned.append({'role': role, 'content': text})
    cleaned = cleaned[-12:]
    while cleaned and cleaned[0]['role'] != 'user':
        cleaned.pop(0)
    # Yangi user xabari qo'shiladi, shuning uchun tarix assistant bilan tugashi kerak.
    if cleaned and cleaned[-1]['role'] == 'user':
        cleaned.pop()
    return cleaned


def ask_claude(system, history, user_text, image_b64=None):
    api_key = getattr(settings, 'ANTHROPIC_API_KEY', '')
    if not api_key:
        raise AIError('AI maslahatchi hozircha sozlanmagan. Keyinroq urinib ko‘ring.')

    content = []
    if image_b64:
        content.append({'type': 'image', 'source': {
            'type': 'base64', 'media_type': 'image/jpeg', 'data': image_b64}})
    content.append({'type': 'text', 'text': user_text or 'Rasmimni ko‘rib, maslahat bering.'})
    messages = history + [{'role': 'user', 'content': content}]

    try:
        resp = requests.post(
            API_URL,
            headers={'x-api-key': api_key, 'anthropic-version': API_VERSION,
                     'content-type': 'application/json'},
            json={'model': settings.AI_MODEL, 'max_tokens': 1500, 'system': system, 'messages': messages},
            timeout=60,
        )
    except requests.RequestException:
        log.exception('Anthropic API ga ulanib bo‘lmadi')
        raise AIError('AI bilan aloqa o‘rnatilmadi. Birozdan keyin qayta urinib ko‘ring.')

    if resp.status_code != 200:
        log.error('Anthropic API xatosi %s: %s', resp.status_code, resp.text[:500])
        if resp.status_code == 429:
            raise AIError('Hozir so‘rovlar juda ko‘p. Bir daqiqadan keyin urinib ko‘ring.')
        raise AIError('AI javob bera olmadi. Birozdan keyin qayta urinib ko‘ring.')

    data = resp.json()
    return ''.join(b.get('text', '') for b in data.get('content', []) if b.get('type') == 'text')
