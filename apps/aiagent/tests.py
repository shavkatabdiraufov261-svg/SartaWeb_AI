import io
import json
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from apps.accounts.models import Profile

User = get_user_model()


def _png():
    buf = io.BytesIO()
    Image.new('RGB', (40, 40), 'gray').save(buf, 'PNG')
    return SimpleUploadedFile('me.png', buf.getvalue(), content_type='image/png')


@override_settings(SUBSCRIPTION_ENFORCED=False, GEMINI_API_KEY='test-key')
class AiAgentTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client_user = User.objects.create_user('c', 'c@x.uz', 'pw12345678')
        Profile.objects.create(user=self.client_user, role=Profile.ROLE_CLIENT, full_name='Mijoz')
        b = User.objects.create_user('b', 'b@x.uz', 'pw12345678')
        self.barber = Profile.objects.create(user=b, role=Profile.ROLE_BARBER, full_name='Ali', shop_name='Ali Barber')
        self.client.force_login(self.client_user)

    def test_page_requires_client_role(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('client_ai')).status_code, 302)
        self.client.force_login(self.client_user)
        self.assertEqual(self.client.get(reverse('client_ai')).status_code, 200)

    @mock.patch('apps.aiagent.views.ask_gemini')
    def test_reply_with_barber_card_and_validation(self, ask):
        ask.return_value = json.dumps({
            'reply': 'Sizga fade yarashadi', 'photo_notes': 'oval yuz', 'service': 'Soch olish',
            'barber_ids': [self.barber.pk, 9999, 'x'],
        })
        r = self.client.post(reverse('client_ai_send'), {'message': 'yordam', 'image': _png()})
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data['photo_notes'], 'oval yuz')
        self.assertEqual(len(data['barbers']), 1)
        self.assertIn('service=Soch olish', data['barbers'][0]['book_url'])
        # Rasm API ga base64 bo'lib ketgan, system promptda sartarosh bor
        args = ask.call_args[0]
        self.assertIn('Ali Barber', args[0])
        self.assertTrue(args[3])

    @mock.patch('apps.aiagent.views.ask_gemini')
    def test_plain_text_fallback_and_bad_service(self, ask):
        ask.return_value = 'Oddiy matn javob'
        d = self.client.post(reverse('client_ai_send'), {'message': 'salom'}).json()
        self.assertEqual(d['reply'], 'Oddiy matn javob')
        ask.return_value = '{"reply":"ok","service":"Yo\'q xizmat","barber_ids":[]}'
        self.assertIsNone(self.client.post(reverse('client_ai_send'), {'message': 'x'}).json()['service'])

    def test_empty_and_get_rejected(self):
        self.assertEqual(self.client.post(reverse('client_ai_send'), {}).status_code, 400)
        self.assertEqual(self.client.get(reverse('client_ai_send')).status_code, 405)

    @override_settings(GEMINI_API_KEY='')
    def test_missing_key_message(self):
        r = self.client.post(reverse('client_ai_send'), {'message': 'salom'})
        self.assertEqual(r.status_code, 400)
        self.assertIn('sozlanmagan', r.json()['error'])

    def test_barber_cannot_use_api(self):
        self.client.force_login(self.barber.user)
        r = self.client.post(reverse('client_ai_send'), {'message': 'salom'})
        self.assertEqual(r.status_code, 302)

    def test_history_normalization(self):
        from .gemini_client import normalize_history
        h = normalize_history([
            {'role': 'assistant', 'content': 'a'}, {'role': 'user', 'content': 'u1'},
            {'role': 'user', 'content': 'u2'}, {'role': 'assistant', 'content': 'b'},
            {'role': 'system', 'content': 'hack'}, {'role': 'user', 'content': 'tashlab ketilgan'},
        ])
        self.assertEqual([m['role'] for m in h], ['user', 'assistant'])
        self.assertEqual(h[0]['content'], 'u1\nu2')
