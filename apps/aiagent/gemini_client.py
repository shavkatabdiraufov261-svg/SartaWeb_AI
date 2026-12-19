"""Google Gemini text and image generation helpers."""
import base64
import io
import logging

import requests
from django.conf import settings
from PIL import Image, ImageOps

log = logging.getLogger(__name__)
API_URL = 'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_SIDE = 1024


class AIError(Exception):
    """Safe, user-facing Gemini error."""


def _api_key():
    key = getattr(settings, 'GEMINI_API_KEY', '')
    if not key or key == 'BU_YERGA_GEMINI_API_KALITINGIZNI_QOYING':
        raise AIError('Gemini API kaliti sozlanmagan. config/settings.py fayliga kalitni kiriting.')
    return key


def prepare_image(uploaded):
    """Resize an uploaded image and return JPEG base64."""
    if uploaded.size > MAX_UPLOAD_BYTES:
        raise AIError('Rasm hajmi 8 MB dan oshmasligi kerak.')
    try:
        uploaded.seek(0)
        img = Image.open(uploaded)
        img = ImageOps.exif_transpose(img).convert('RGB')
        img.thumbnail((MAX_SIDE, MAX_SIDE))
        buf = io.BytesIO()
        img.save(buf, format='JPEG', quality=88)
    except Exception:
        raise AIError('Rasmni o‘qib bo‘lmadi. JPG yoki PNG rasm yuklang.')
    return base64.b64encode(buf.getvalue()).decode('ascii')


def normalize_history(history):
    cleaned = []
    for item in history if isinstance(history, list) else []:
        if not isinstance(item, dict):
            continue
        role, content = item.get('role'), item.get('content')
        if role not in ('user', 'assistant') or not isinstance(content, str) or not content.strip():
            continue
        content = content[:3000]
        gemini_role = 'model' if role == 'assistant' else 'user'
        if cleaned and cleaned[-1]['role'] == gemini_role:
            cleaned[-1]['parts'][0]['text'] += '\n' + content
        else:
            cleaned.append({'role': gemini_role, 'parts': [{'text': content}]})
    cleaned = cleaned[-12:]
    while cleaned and cleaned[0]['role'] != 'user':
        cleaned.pop(0)
    if cleaned and cleaned[-1]['role'] == 'user':
        cleaned.pop()
    return cleaned


def _post_gemini(model, payload, timeout=120):
    key = _api_key()
    try:
        response = requests.post(
            API_URL.format(model=model),
            params={'key': key},
            json=payload,
            timeout=timeout,
        )
    except requests.Timeout:
        log.exception('Gemini request timed out')
        raise AIError('Gemini javob berishi uchun ko‘p vaqt ketdi. Qayta urinib ko‘ring.')
    except requests.RequestException:
        log.exception('Gemini connection failed')
        raise AIError('Gemini bilan aloqa o‘rnatilmadi. Internet yoki API ulanishini tekshiring.')

    if response.status_code != 200:
        try:
            error = response.json().get('error', {})
            message = error.get('message', '')
            status = error.get('status', '')
        except (ValueError, AttributeError):
            message, status = '', ''
        log.error('Gemini HTTP %s (%s): %s', response.status_code, status, message[:600])
        if response.status_code == 400:
            raise AIError('Gemini so‘rovi noto‘g‘ri (HTTP 400). Rasm formati yoki model sozlamasini tekshiring.')
        if response.status_code in (401, 403):
            raise AIError('Gemini API kaliti noto‘g‘ri yoki API ruxsati yo‘q (HTTP %s).' % response.status_code)
        if response.status_code == 404:
            raise AIError('Gemini modeli topilmadi (HTTP 404). AI_MODEL yoki AI_IMAGE_MODEL nomini tekshiring.')
        if response.status_code == 429:
            raise AIError('Gemini so‘rov limiti tugadi. Birozdan keyin urinib ko‘ring.')
        raise AIError('Gemini server xatosi (HTTP %s). Keyinroq urinib ko‘ring.' % response.status_code)
    try:
        return response.json()
    except ValueError:
        raise AIError('Gemini javobi JSON formatida emas.')


def ask_gemini(system, history, user_text, image_b64=None):
    parts = []
    if image_b64:
        parts.append({'inlineData': {'mimeType': 'image/jpeg', 'data': image_b64}})
    parts.append({'text': user_text or 'Rasmimni ko‘rib, maslahat bering.'})
    payload = {
        'systemInstruction': {'parts': [{'text': system}]},
        'contents': history + [{'role': 'user', 'parts': parts}],
        'generationConfig': {'maxOutputTokens': 1800, 'temperature': 0.4},
    }
    data = _post_gemini(getattr(settings, 'AI_MODEL', 'gemini-2.5-flash'), payload)
    try:
        parts = data['candidates'][0]['content']['parts']
        return ''.join(p.get('text', '') for p in parts if isinstance(p, dict) and p.get('text'))
    except (KeyError, IndexError, TypeError):
        log.error('Unexpected Gemini response: %s', str(data)[:800])
        raise AIError('Gemini javobini o‘qib bo‘lmadi. Qayta urinib ko‘ring.')


def generate_hairstyle_image(image_b64, instruction):
    """Edit the customer's own portrait and return generated image base64 + text."""
    prompt = (
        'Edit the attached customer portrait photo to show a realistic new hairstyle. '
        'Change ONLY the hair: haircut, hair length, styling and hair shape. '
        'Preserve the exact same person and identity, face shape, facial features, skin tone, '
        'age, expression, pose, clothing and background. Do not change or beautify the face. '
        'Make the result photorealistic and suitable as a real salon hairstyle preview. '
        'Requested hairstyle / customer instruction: ' + (instruction or 'Choose a flattering hairstyle for this person.')
    )
    payload = {
        'contents': [{
            'role': 'user',
            'parts': [
                {'inlineData': {'mimeType': 'image/jpeg', 'data': image_b64}},
                {'text': prompt},
            ],
        }],
        'generationConfig': {
            'responseModalities': ['TEXT', 'IMAGE'],
        },
    }
    data = _post_gemini(getattr(settings, 'AI_IMAGE_MODEL', 'gemini-3.1-flash-image'), payload, timeout=180)
    try:
        parts = data['candidates'][0]['content']['parts']
    except (KeyError, IndexError, TypeError):
        log.error('No image candidate in Gemini response: %s', str(data)[:800])
        raise AIError('Gemini rasm yaratmadi. Boshqa soch turmagini so‘rab ko‘ring.')

    image_data, mime_type, reply = None, 'image/png', ''
    for part in parts:
        if not isinstance(part, dict):
            continue
        if part.get('text'):
            reply += part['text'] + '\n'
        inline = part.get('inlineData') or part.get('inline_data')
        if inline and inline.get('data'):
            image_data = inline['data']
            mime_type = inline.get('mimeType') or inline.get('mime_type') or 'image/png'
            break
    if not image_data:
        raise AIError('Gemini matnli javob berdi, ammo rasm qaytarmadi. AI_IMAGE_MODEL ruxsatini tekshiring.')
    return image_data, mime_type, reply.strip()


def stream_gemini(system, history, user_text, image_b64=None):
    """Yield text fragments from Gemini's SSE streaming endpoint."""
    key = _api_key()
    parts = []
    if image_b64:
        parts.append({'inlineData': {'mimeType': 'image/jpeg', 'data': image_b64}})
    parts.append({'text': user_text or 'Rasmimni ko‘rib, maslahat bering.'})
    payload = {
        'systemInstruction': {'parts': [{'text': system}]},
        'contents': history + [{'role': 'user', 'parts': parts}],
        'generationConfig': {'maxOutputTokens': 1200, 'temperature': 0.4},
    }
    url = 'https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent'.format(
        model=getattr(settings, 'AI_MODEL', 'gemini-2.5-flash'))
    try:
        with requests.post(url, params={'key': key, 'alt': 'sse'}, json=payload,
                           headers={'Accept': 'text/event-stream'}, stream=True, timeout=(10, 120)) as response:
            if response.status_code != 200:
                try:
                    detail = response.json().get('error', {}).get('message', '')
                except Exception:
                    detail = ''
                log.error('Gemini stream HTTP %s: %s', response.status_code, detail[:500])
                if response.status_code == 404:
                    raise AIError('Gemini modeli topilmadi. AI_MODEL nomini tekshiring.')
                if response.status_code in (401, 403):
                    raise AIError('Gemini API kaliti noto‘g‘ri yoki ruxsat yo‘q.')
                if response.status_code == 429:
                    raise AIError('Gemini so‘rov limiti tugadi. Keyinroq urinib ko‘ring.')
                raise AIError('Gemini server xatosi (HTTP %s).' % response.status_code)
            for line in response.iter_lines(decode_unicode=True):
                if not line:
                    continue
                if isinstance(line, bytes):
                    line = line.decode('utf-8', errors='ignore')
                if not line.startswith('data:'):
                    continue
                raw = line[5:].strip()
                if raw == '[DONE]':
                    break
                try:
                    item = __import__('json').loads(raw)
                    candidate = item.get('candidates', [{}])[0]
                    chunk = ''.join(part.get('text', '') for part in candidate.get('content', {}).get('parts', []) if isinstance(part, dict))
                    if chunk:
                        yield chunk
                except (ValueError, IndexError, TypeError, AttributeError):
                    continue
    except requests.Timeout:
        raise AIError('Gemini javobi vaqtida kelmadi. Qayta urinib ko‘ring.')
    except requests.RequestException:
        log.exception('Gemini streaming connection failed')
        raise AIError('Gemini bilan aloqa uzildi. Internet yoki API kalitini tekshiring.')
