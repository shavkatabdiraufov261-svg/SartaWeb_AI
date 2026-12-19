import json
import logging
import re

from django.core.cache import cache
from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.roles import client_required
from apps.orders.services import SERVICE_DURATION, SERVICES

from .gemini_client import (AIError, ask_gemini, generate_hairstyle_image,
                            normalize_history, prepare_image, stream_gemini)
from .prompts import build_system

log = logging.getLogger(__name__)
HOURLY_LIMIT = 40


@client_required
def chat_page(request):
    return render(request, 'aiagent/chat.html', {'services': SERVICES})


def _parse_json_reply(text):
    """Modeldan kelgan JSON ni xavfsiz o'qiydi; bo'lmasa butun matnni javob sifatida oladi."""
    text = text.strip()
    start, end = text.find('{'), text.rfind('}')
    if start != -1 and end > start:
        try:
            data = json.loads(text[start:end + 1])
            if isinstance(data, dict) and isinstance(data.get('reply'), str):
                return data
        except ValueError:
            pass
    return {'reply': re.sub(r'^```(?:json)?|```$', '', text).strip()}


def _rate_limited(user):
    key = f'aiagent:{user.pk}:{timezone.now():%Y%m%d%H}'
    cache.add(key, 0, 3600)
    try:
        return cache.incr(key) > HOURLY_LIMIT
    except ValueError:
        return False


@client_required
@require_POST
def chat_api(request):
    message = request.POST.get('message', '').strip()[:2000]
    image = request.FILES.get('image')
    if not message and not image:
        return JsonResponse({'error': 'Savol yozing yoki rasm yuklang.'}, status=400)
    if _rate_limited(request.user):
        return JsonResponse({'error': 'Bir soatlik limit tugadi. Birozdan keyin yana yozing.'}, status=429)

    try:
        history = normalize_history(json.loads(request.POST.get('history') or '[]'))
    except ValueError:
        history = []
    photo_notes = request.POST.get('photo_notes', '')[:600]

    try:
        image_b64 = prepare_image(image) if image else None
        wants_image = bool(re.search(
            r'(rasm yarat|rasmda ko.rsat|surat yarat|sochimni o.gartir|soch turmagini o.gartir|'
            r'o.gartirib|o‘zgartirib|menga mos soch|yangi soch turmak|soch turmagimni)',
            message, re.IGNORECASE
        ))
        if wants_image:
            if not image_b64:
                return JsonResponse({
                    'error': 'Soch turmagini rasmingizda ko‘rsatish uchun avval o‘z suratingizni biriktiring.'
                }, status=400)
            generated, mime, image_reply = generate_hairstyle_image(image_b64, message)
            return JsonResponse({
                'reply': image_reply or 'Mana, siz uchun yangi soch turmagi varianti!',
                'generated_image': generated,
                'generated_mime': mime,
                'photo_notes': photo_notes,
                'service': None,
                'barbers': [],
            })
        barbers, system = build_system(photo_notes)
        # Matnli javobni SSE orqali brauzerga darhol uzatamiz.
    except AIError as exc:
        return JsonResponse({'error': str(exc)}, status=502)

    def event_stream():
        raw_parts = []
        try:
            for piece in stream_gemini(system, history, message, image_b64):
                raw_parts.append(piece)
                yield 'data: ' + json.dumps({'type': 'token', 'text': piece}, ensure_ascii=False) + '\n\n'
            data = _parse_json_reply(''.join(raw_parts))
            service = data.get('service') if data.get('service') in SERVICE_DURATION else None
            cards = []
            for bid in (data.get('barber_ids') or [])[:3]:
                profile = barbers.get(bid) if isinstance(bid, int) else None
                if not profile:
                    continue
                book = reverse('book_shop', args=[profile.pk])
                cards.append({
                    'id': profile.pk, 'name': profile.full_name, 'shop': profile.shop_name,
                    'address': profile.address, 'rating': profile.rating_avg,
                    'reviews': profile.review_count, 'experience': profile.experience_years,
                    'profile_url': reverse('shop_detail', args=[profile.pk]),
                    'book_url': book + (f'?service={service}' if service else ''),
                })
            notes = data.get('photo_notes')
            yield 'data: ' + json.dumps({
                'type': 'done', 'reply': data['reply'],
                'photo_notes': notes if isinstance(notes, str) else photo_notes,
                'service': service, 'barbers': cards,
            }, ensure_ascii=False) + '\n\n'
        except AIError as exc:
            yield 'data: ' + json.dumps({'type': 'error', 'error': str(exc)}, ensure_ascii=False) + '\n\n'
        except Exception:
            log.exception('AI streaming response failed')
            yield 'data: ' + json.dumps({'type': 'error', 'error': 'AI javobini olishda xatolik yuz berdi.'}, ensure_ascii=False) + '\n\n'

    response = StreamingHttpResponse(event_stream(), content_type='text/event-stream; charset=utf-8')
    response['Cache-Control'] = 'no-cache, no-transform'
    response['X-Accel-Buffering'] = 'no'
    return response
