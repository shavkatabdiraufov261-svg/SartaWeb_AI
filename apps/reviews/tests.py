from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from apps.accounts.models import Profile

from .models import BarberReview, SiteComment
from .services import ranked

User = get_user_model()


def make(email, role, name=''):
    u = User.objects.create_user(username=email, email=email, password='pass12345')
    p = Profile.objects.create(user=u, role=role, full_name=name)
    return u, p


@override_settings(SUBSCRIPTION_ENFORCED=False)
class ReviewTests(TestCase):
    def setUp(self):
        self.c1, _ = make('c1@x.uz', Profile.ROLE_CLIENT, 'Ali')
        self.c2, _ = make('c2@x.uz', Profile.ROLE_CLIENT, 'Vali')
        self.c3, _ = make('c3@x.uz', Profile.ROLE_CLIENT, 'Sami')
        _, self.b_new = make('b1@x.uz', Profile.ROLE_BARBER, 'Yangi')      # bitta 5 yulduz
        _, self.b_pro = make('b2@x.uz', Profile.ROLE_BARBER, 'Tajribali')  # 3 ta, o'rtacha 4.7
        _, self.b_none = make('b3@x.uz', Profile.ROLE_BARBER, 'Bahosiz')   # baho yo'q
        _, self.b_bad = make('b4@x.uz', Profile.ROLE_BARBER, 'Yomon')      # bitta 1 yulduz

    def add(self, barber, author, rating, text=''):
        return BarberReview.objects.create(barber=barber, author=author, rating=rating, text=text)

    def test_ranking_prefers_many_good_reviews_and_demotes_bad(self):
        self.add(self.b_new, self.c1, 5)
        for c, r in ((self.c1, 5), (self.c2, 5), (self.c3, 4)):
            self.add(self.b_pro, c, r)
        self.add(self.b_bad, self.c1, 1)
        order = [p.full_name for p in ranked(Profile.objects.filter(role=Profile.ROLE_BARBER))]
        self.assertEqual(order, ['Tajribali', 'Yangi', 'Bahosiz', 'Yomon'])

    def test_ranked_exposes_avg_and_count(self):
        self.add(self.b_pro, self.c1, 5)
        self.add(self.b_pro, self.c2, 4)
        top = ranked(Profile.objects.filter(role=Profile.ROLE_BARBER))[0]
        self.assertEqual((top.rating_avg, top.review_count), (4.5, 2))
        none = [p for p in ranked(Profile.objects.filter(role=Profile.ROLE_BARBER)) if p.full_name == 'Bahosiz'][0]
        self.assertIsNone(none.rating_avg)

    def test_client_dashboard_lists_best_first_with_stars(self):
        self.add(self.b_pro, self.c1, 5, 'Zo‘r')
        self.client.force_login(self.c2)
        html = self.client.get('/mijoz/').content.decode()
        self.assertLess(html.index('Tajribali'), html.index('Bahosiz'))
        self.assertIn('★★★★★', html)
        self.assertIn('Hali baholanmagan', html)

    def test_client_can_rate_and_update_one_review(self):
        self.client.force_login(self.c1)
        url = f'/mijoz/sartaroshxona/{self.b_new.pk}/baho/'
        self.client.post(url, {'rating': '4', 'text': 'Yaxshi'})
        self.client.post(url, {'rating': '5', 'text': 'Juda yaxshi'})
        r = BarberReview.objects.get()
        self.assertEqual((r.rating, r.text), (5, 'Juda yaxshi'))

    def test_invalid_rating_rejected(self):
        self.client.force_login(self.c1)
        for bad in ('0', '6', 'x', ''):
            self.client.post(f'/mijoz/sartaroshxona/{self.b_new.pk}/baho/', {'rating': bad})
        self.assertEqual(BarberReview.objects.count(), 0)

    def test_barber_cannot_rate_and_cannot_rate_non_barber(self):
        b_user = self.b_new.user
        self.client.force_login(b_user)
        self.client.post(f'/mijoz/sartaroshxona/{self.b_pro.pk}/baho/', {'rating': '5'})
        self.assertEqual(BarberReview.objects.count(), 0)
        self.client.force_login(self.c1)
        client_profile = Profile.objects.get(user=self.c2)
        r = self.client.post(f'/mijoz/sartaroshxona/{client_profile.pk}/baho/', {'rating': '5'})
        self.assertEqual(r.status_code, 404)

    def test_shop_page_shows_reviews_without_emails(self):
        self.add(self.b_new, self.c2, 4, 'Chiroyli qirqdi')
        self.client.force_login(self.c1)
        html = self.client.get(f'/mijoz/sartaroshxona/{self.b_new.pk}/profil/').content.decode()
        self.assertIn('Chiroyli qirqdi', html)
        self.assertIn('Vali', html)
        self.assertNotIn('c2@x.uz', html)

    def test_user_can_delete_only_own_review(self):
        mine = self.add(self.b_new, self.c1, 5)
        self.client.force_login(self.c2)
        self.assertEqual(self.client.post(f'/mijoz/baho/{mine.pk}/ochirish/').status_code, 404)
        self.client.force_login(self.c1)
        self.client.post(f'/mijoz/baho/{mine.pk}/ochirish/')
        self.assertEqual(BarberReview.objects.count(), 0)

    # ---- sayt izohlari ----
    def test_barber_and_client_can_both_comment_on_site(self):
        for u in (self.c1, self.b_new.user):
            self.client.force_login(u)
            self.client.post('/izohlar/', {'text': f'Salom {u.pk}'})
        self.assertEqual(SiteComment.objects.count(), 2)
        html = self.client.get('/izohlar/').content.decode()
        self.assertIn('Sartarosh', html)
        self.assertIn('Mijoz', html)
        self.assertNotIn('c1@x.uz', html)

    def test_site_comment_validation_and_flood_limit(self):
        self.client.force_login(self.c1)
        self.client.post('/izohlar/', {'text': '   '})
        self.client.post('/izohlar/', {'text': 'x' * 501})
        self.assertEqual(SiteComment.objects.count(), 0)
        self.client.post('/izohlar/', {'text': 'birinchi'})
        self.client.post('/izohlar/', {'text': 'darhol ikkinchi'})
        self.assertEqual(SiteComment.objects.count(), 1)

    def test_site_comment_delete_rules(self):
        c = SiteComment.objects.create(user=self.c1, text='mening izohim')
        self.client.force_login(self.c2)
        self.client.post(f'/izohlar/{c.pk}/ochirish/')
        self.assertEqual(SiteComment.objects.count(), 1)
        self.client.force_login(self.c1)
        self.client.post(f'/izohlar/{c.pk}/ochirish/')
        self.assertEqual(SiteComment.objects.count(), 0)

    def test_barber_sees_ratings_given_to_him_on_comments_page(self):
        self.add(self.b_pro, self.c1, 5, 'Ustoz!')
        self.client.force_login(self.b_pro.user)
        self.assertIn('Ustoz!', self.client.get('/izohlar/').content.decode())

    def test_comments_page_requires_login(self):
        self.assertEqual(self.client.get('/izohlar/').status_code, 302)


class SettingsTests(TestCase):
    def test_card_and_both_telegram_accounts(self):
        self.assertEqual(settings.SUBSCRIPTION_CARD_NUMBER, '9860160635462114')
        self.assertEqual(settings.TELEGRAM_CHAT_IDS[:2], ['7538417483', '279758408'])

    @override_settings(SUBSCRIPTION_ENFORCED=False)
    def test_pwa_install_prompt_and_manifest(self):
        self.assertIn('beforeinstallprompt', self.client.get('/').content.decode())
        m = self.client.get('/manifest.webmanifest').json()
        self.assertEqual(m['display'], 'standalone')


class GoogleButtonTests(TestCase):
    URLS = ('/accounts/sartarosh/kirish/', '/accounts/mijoz/kirish/', '/accounts/sartarosh/royxat/', '/accounts/mijoz/royxat/')

    def test_hidden_without_keys(self):
        for url in self.URLS:
            html = self.client.get(url).content.decode()
            self.assertNotIn('Google orqali', html, url)
            self.assertIn('type="password"', html, url)  # email/parol bilan kirish ishlayveradi

    def test_shown_with_keys(self):
        keys = {'google': {'APP': {'client_id': 'id', 'secret': 'sec', 'key': ''}}}
        with override_settings(SOCIALACCOUNT_PROVIDERS=keys):
            for url in self.URLS:
                self.assertIn('Google orqali', self.client.get(url).content.decode(), url)
