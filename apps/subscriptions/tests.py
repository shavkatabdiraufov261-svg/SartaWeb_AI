import io
import shutil
from datetime import timedelta
from unittest import mock

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from apps.accounts.models import Profile

from .models import Payment, Subscription

User = get_user_model()
FREE = 'alibekmadaliyev96@gmail.com'


def png(name='chek.png', fmt='PNG'):
    buf = io.BytesIO()
    Image.new('RGB', (40, 40), 'white').save(buf, fmt)
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


def make_user(email, role=Profile.ROLE_CLIENT, **kw):
    u = User.objects.create_user(username=email, email=email, password='pass12345', **kw)
    Profile.objects.create(user=u, role=role)
    return u


@override_settings(TELEGRAM_BOT_TOKEN='123:TEST', TELEGRAM_CHAT_IDS=['111', '222'])
class SubscriptionTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(settings.BASE_DIR / 'private_media', ignore_errors=True)

    def login(self, user):
        self.client.force_login(user)

    # ---- kirish cheklovi ----
    def test_anonymous_not_redirected_to_subscribe(self):
        self.assertEqual(self.client.get('/').status_code, 200)

    def test_unpaid_user_is_sent_to_subscribe(self):
        self.login(make_user('a@x.uz'))
        for url in ('/mijoz/', '/sartarosh/'):
            r = self.client.get(url)
            self.assertRedirects(r, '/obuna/', fetch_redirect_response=False)

    def test_unpaid_user_can_see_home_and_subscribe_and_logout_pages(self):
        self.login(make_user('a@x.uz'))
        self.assertEqual(self.client.get('/').status_code, 200)
        self.assertEqual(self.client.get('/obuna/').status_code, 200)

    def test_subscribe_page_shows_price_card_and_form(self):
        self.login(make_user('a@x.uz'))
        html = self.client.get('/obuna/').content.decode()
        self.assertIn('50 000 so‘m', html)
        self.assertIn('9860 1606 3546 2114', html)
        self.assertIn('type="file"', html)

    def test_paid_user_has_access(self):
        u = make_user('a@x.uz')
        Subscription.objects.create(user=u, paid_until=timezone.now() + timedelta(days=3))
        self.login(u)
        r = self.client.get('/mijoz/')
        self.assertNotEqual(r.headers.get('Location'), '/obuna/')

    def test_expired_subscription_is_blocked(self):
        u = make_user('a@x.uz')
        Subscription.objects.create(user=u, paid_until=timezone.now() - timedelta(days=1))
        self.login(u)
        self.assertRedirects(self.client.get('/mijoz/'), '/obuna/', fetch_redirect_response=False)

    # ---- tekin hisob ----
    def test_free_email_with_google_is_not_asked(self):
        u = make_user(FREE)
        SocialAccount.objects.create(user=u, provider='google', uid='1')
        self.login(u)
        self.assertNotEqual(self.client.get('/mijoz/').headers.get('Location'), '/obuna/')

    def test_free_email_verified_is_not_asked(self):
        u = make_user(FREE.upper())
        EmailAddress.objects.create(user=u, email=FREE, verified=True, primary=True)
        self.login(u)
        self.assertNotEqual(self.client.get('/mijoz/').headers.get('Location'), '/obuna/')

    def test_free_email_unverified_password_signup_is_still_asked(self):
        u = make_user(FREE)  # hech qanday tasdiq yo'q
        EmailAddress.objects.create(user=u, email=FREE, verified=False, primary=True)
        self.login(u)
        self.assertRedirects(self.client.get('/mijoz/'), '/obuna/', fetch_redirect_response=False)

    def test_superuser_is_not_asked(self):
        u = User.objects.create_superuser('boss', 'boss@x.uz', 'pass12345')
        Profile.objects.create(user=u, role=Profile.ROLE_BARBER)
        self.login(u)
        self.assertNotEqual(self.client.get('/sartarosh/').headers.get('Location'), '/obuna/')

    # ---- chek yuborish ----
    @mock.patch('apps.subscriptions.telegram.requests.post')
    def test_upload_creates_pending_payment_and_notifies_two_chats(self, post):
        post.return_value.ok = True
        self.login(make_user('a@x.uz'))
        r = self.client.post('/obuna/', {'screenshot': png()})
        self.assertRedirects(r, '/obuna/', fetch_redirect_response=False)
        p = Payment.objects.get()
        self.assertEqual(p.status, Payment.STATUS_PENDING)
        self.assertEqual(p.amount, 50000)
        self.assertTrue(p.telegram_sent)
        self.assertEqual(post.call_count, 2)
        chat_ids = sorted(c.kwargs['data']['chat_id'] for c in post.call_args_list)
        self.assertEqual(chat_ids, ['111', '222'])
        self.assertIn('sendPhoto', post.call_args_list[0].args[0])
        self.assertIn('/admin/subscriptions/payment/', post.call_args_list[0].kwargs['data']['caption'])

    @mock.patch('apps.subscriptions.telegram.requests.post')
    def test_falls_back_to_document_when_photo_rejected(self, post):
        post.side_effect = lambda url, **kw: mock.Mock(ok='sendDocument' in url)
        self.login(make_user('a@x.uz'))
        self.client.post('/obuna/', {'screenshot': png()})
        self.assertTrue(Payment.objects.get().telegram_sent)

    @mock.patch('apps.subscriptions.telegram.requests.post', side_effect=OSError('no network'))
    def test_telegram_failure_does_not_break_upload(self, post):
        self.login(make_user('a@x.uz'))
        r = self.client.post('/obuna/', {'screenshot': png()})
        self.assertEqual(r.status_code, 302)
        p = Payment.objects.get()
        self.assertFalse(p.telegram_sent)

    @mock.patch('apps.subscriptions.telegram.requests.post')
    def test_non_image_is_rejected(self, post):
        self.login(make_user('a@x.uz'))
        bad = SimpleUploadedFile('x.txt', b'hello', content_type='text/plain')
        r = self.client.post('/obuna/', {'screenshot': bad})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Payment.objects.count(), 0)
        post.assert_not_called()

    @mock.patch('apps.subscriptions.telegram.requests.post')
    def test_other_image_types_are_accepted(self, post):
        post.return_value.ok = True
        self.login(make_user('a@x.uz'))
        for i, (name, fmt) in enumerate([('a.jpg', 'JPEG'), ('b.webp', 'WEBP'), ('c.gif', 'GIF')]):
            Payment.objects.all().delete()
            self.client.post('/obuna/', {'screenshot': png(name, fmt)})
            self.assertEqual(Payment.objects.count(), 1, name)

    @mock.patch('apps.subscriptions.telegram.requests.post')
    def test_cannot_submit_twice_while_pending(self, post):
        post.return_value.ok = True
        self.login(make_user('a@x.uz'))
        self.client.post('/obuna/', {'screenshot': png()})
        self.client.post('/obuna/', {'screenshot': png()})
        self.assertEqual(Payment.objects.count(), 1)

    # ---- tasdiqlash ----
    @mock.patch('apps.subscriptions.telegram.requests.post')
    def test_approval_grants_30_days_once(self, post):
        post.return_value.ok = True
        u = make_user('a@x.uz')
        self.login(u)
        self.client.post('/obuna/', {'screenshot': png()})
        p = Payment.objects.get()
        self.assertTrue(p.approve())
        self.assertFalse(p.approve())  # ikkinchi marta bosilsa uzaytirmaydi
        sub = Subscription.objects.get(user=u)
        delta = sub.paid_until - timezone.now()
        self.assertTrue(timedelta(days=29, hours=23) < delta <= timedelta(days=30))
        self.assertNotEqual(self.client.get('/mijoz/').headers.get('Location'), '/obuna/')

    def test_renewal_extends_from_current_end(self):
        u = make_user('a@x.uz')
        end = timezone.now() + timedelta(days=10)
        Subscription.objects.create(user=u, paid_until=end)
        p = Payment.objects.create(user=u, screenshot=png(), amount=50000)
        p.approve()
        self.assertEqual(Subscription.objects.get(user=u).paid_until, end + timedelta(days=30))

    def test_rejected_user_can_resubmit(self):
        u = make_user('a@x.uz')
        p = Payment.objects.create(user=u, screenshot=png(), amount=50000)
        p.reject()
        self.login(u)
        with mock.patch('apps.subscriptions.telegram.requests.post') as post:
            post.return_value.ok = True
            self.client.post('/obuna/', {'screenshot': png()})
        self.assertEqual(Payment.objects.count(), 2)

    def test_receipt_image_is_staff_only(self):
        u = make_user('a@x.uz')
        p = Payment.objects.create(user=u, screenshot=png(), amount=50000)
        self.login(u)
        self.assertEqual(self.client.get(f'/obuna/chek/{p.pk}/').status_code, 302)  # adminga yo'naltiradi
        admin = User.objects.create_superuser('boss', 'boss@x.uz', 'pass12345')
        self.login(admin)
        r = self.client.get(f'/obuna/chek/{p.pk}/')
        self.assertEqual(r.status_code, 200)
        b''.join(r.streaming_content)

    def test_admin_actions_work(self):
        u = make_user('a@x.uz')
        p = Payment.objects.create(user=u, screenshot=png(), amount=50000)
        admin = User.objects.create_superuser('boss', 'boss@x.uz', 'pass12345')
        self.login(admin)
        r = self.client.post('/admin/subscriptions/payment/', {
            'action': 'tasdiqlash', '_selected_action': [p.pk]}, follow=True)
        self.assertEqual(r.status_code, 200)
        p.refresh_from_db()
        self.assertEqual(p.status, Payment.STATUS_APPROVED)
        self.assertEqual(self.client.get(f'/admin/subscriptions/payment/{p.pk}/change/').status_code, 200)


class InstallPageTests(TestCase):
    def test_install_page_is_public_and_open_for_unpaid_users(self):
        self.assertEqual(self.client.get('/ilova/').status_code, 200)
        self.client.force_login(make_user('u@x.uz'))
        r = self.client.get('/ilova/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('beforeinstallprompt', r.content.decode())

    def test_landing_links_to_install_page(self):
        self.assertIn('/ilova/', self.client.get('/').content.decode())


class UploadFieldTests(TestCase):
    def test_file_input_is_not_display_none_so_phones_can_open_gallery(self):
        self.client.force_login(make_user('u@x.uz'))
        html = self.client.get('/obuna/').content.decode()
        self.assertIn('opacity: 0', html)
        self.assertNotIn('.drop input { display: none', html)
        self.assertIn('accept="image/*"', html)
        self.assertIn('enctype="multipart/form-data"', html)


class FakeResp:
    def __init__(self, ok=True, description='', status=200):
        self.ok, self.status_code, self._d = ok, status, description

    def json(self):
        return {'ok': self.ok, 'description': self._d}


def fake_telegram(blocked=()):
    """Telegram o'rnini bosadi: `blocked` dagi chat ID larga yuborish rad etiladi (403)."""
    def post(url, data=None, files=None, timeout=None):
        if str(data['chat_id']) in blocked:
            return FakeResp(False, "Forbidden: bot can't initiate conversation with a user", 403)
        return FakeResp(True)
    return post


@override_settings(TELEGRAM_BOT_TOKEN='123:TEST', TELEGRAM_CHAT_IDS=['7538417483', '279758408'])
class BothAccountsTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(settings.BASE_DIR / 'private_media', ignore_errors=True)

    def send_receipt(self, blocked=()):
        u = make_user('a@x.uz')
        self.client.force_login(u)
        with mock.patch('apps.subscriptions.telegram.requests.post', side_effect=fake_telegram(blocked)) as post:
            self.client.post('/obuna/', {'screenshot': png()})
        return Payment.objects.get(), post

    def test_both_accounts_receive_the_receipt(self):
        p, post = self.send_receipt()
        self.assertEqual(sorted(c.kwargs['data']['chat_id'] for c in post.call_args_list), ['279758408', '7538417483'])
        self.assertTrue(p.telegram_sent)
        self.assertEqual(p.telegram_report.count('✅'), 2)

    def test_report_names_the_account_that_did_not_get_it(self):
        p, _ = self.send_receipt(blocked={'279758408'})
        self.assertTrue(p.telegram_sent)  # birinchisiga yetdi
        self.assertIn('7538417483: ✅', p.telegram_report)
        self.assertIn('279758408: ❌', p.telegram_report)
        self.assertIn('/start', p.telegram_report)  # nima qilish kerakligi aytilgan

    def test_one_failure_does_not_stop_the_other(self):
        _, post = self.send_receipt(blocked={'7538417483'})
        sent_to = [c.kwargs['data']['chat_id'] for c in post.call_args_list]
        self.assertIn('279758408', sent_to)

    def test_test_page_is_staff_only_and_reports_each_account(self):
        self.client.force_login(make_user('a@x.uz'))
        self.assertEqual(self.client.get('/obuna/telegram-test/').status_code, 302)
        self.client.force_login(User.objects.create_superuser('boss', 'boss@x.uz', 'pass12345'))
        with mock.patch('apps.subscriptions.telegram.requests.post', side_effect=fake_telegram({'279758408'})):
            html = self.client.get('/obuna/telegram-test/').content.decode()
        self.assertIn('7538417483', html)
        self.assertIn('xabar yetib bordi', html)
        self.assertIn('yetib bormadi', html)

    def test_admin_resend_action(self):
        p, _ = self.send_receipt(blocked={'279758408'})
        self.client.force_login(User.objects.create_superuser('boss', 'boss@x.uz', 'pass12345'))
        with mock.patch('apps.subscriptions.telegram.requests.post', side_effect=fake_telegram()):
            r = self.client.post('/admin/subscriptions/payment/', {
                'action': 'qayta_yuborish', '_selected_action': [p.pk]}, follow=True)
        self.assertEqual(r.status_code, 200)
        p.refresh_from_db()
        self.assertEqual(p.telegram_report.count('✅'), 2)

    @override_settings(TELEGRAM_BOT_TOKEN='')
    def test_missing_token_is_explained(self):
        p, _ = self.send_receipt()
        self.assertFalse(p.telegram_sent)
        self.assertIn('TELEGRAM_BOT_TOKEN', p.telegram_report)
