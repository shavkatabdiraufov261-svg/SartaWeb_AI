import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Profile, PortfolioPhoto, PortfolioVideo

TMP_MEDIA = tempfile.mkdtemp()

# 1x1 PNG
PNG = (b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89'
       b'\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x9a\xa0\xa0\x00\x00\x00\x00IEND\xaeB`\x82')


@override_settings(MEDIA_ROOT=TMP_MEDIA, SUBSCRIPTION_ENFORCED=False)
class BarberProfileTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def register_barber(self, **extra):
        data = {
            'shop_name': 'Sarta Barber', 'full_name': 'Alibek Madaliyev', 'phone': '+998901234567',
            'address': 'Chilonzor, Toshkent', 'latitude': '41.275000', 'longitude': '69.203000',
            'experience_years': '6', 'bio': 'Fade ustasi', 'diplomas': 'Barber Academy 2020',
            'email': 'ali@example.com', 'password1': 'Str0ngPass!word', 'password2': 'Str0ngPass!word',
            'diploma_images': SimpleUploadedFile('d.png', PNG, content_type='image/png'),
            'work_images': SimpleUploadedFile('w.png', PNG, content_type='image/png'),
            'work_videos': SimpleUploadedFile('v.mp4', b'\x00\x00\x00\x18ftypmp42', content_type='video/mp4'),
        }
        data.update(extra)
        return self.client.post(reverse('barber_register'), data)

    def test_register_saves_everything(self):
        r = self.register_barber()
        self.assertEqual(r.status_code, 302)
        p = Profile.objects.get(user__email='ali@example.com')
        self.assertEqual((p.latitude, p.longitude), (41.275, 69.203))
        self.assertEqual(p.experience_years, 6)
        self.assertEqual(p.photos.filter(kind='diploma').count(), 1)
        self.assertEqual(p.photos.filter(kind='work').count(), 1)
        self.assertEqual(p.videos.count(), 1)

    def test_bad_video_is_skipped(self):
        self.register_barber(work_videos=SimpleUploadedFile('x.exe', b'MZ', content_type='application/octet-stream'))
        self.assertEqual(PortfolioVideo.objects.count(), 0)

    def test_half_coordinates_rejected(self):
        r = self.register_barber(longitude='')
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(email='ali@example.com').exists())

    def test_client_sees_details_and_search(self):
        self.register_barber()
        self.client.logout()
        c = self.client
        c.post(reverse('client_register'), {
            'full_name': 'Mijoz', 'phone': '+998900000000', 'email': 'm@example.com',
            'password1': 'Str0ngPass!word', 'password2': 'Str0ngPass!word'})
        shop = Profile.objects.get(role='barber')

        for q, expected in [('', 1), ('Alibek', 1), ('sarta', 1), ('chilonzor', 1), ('yo‘q-narsa', 0)]:
            r = c.get(reverse('client_dashboard'), {'q': q})
            self.assertEqual(len(r.context['shops']), expected, q)
        self.assertEqual(len(c.get(reverse('client_dashboard')).context['map_shops']), 1)

        r = c.get(reverse('shop_detail', args=[shop.pk]))
        self.assertContains(r, 'Chilonzor, Toshkent')
        self.assertContains(r, '6 yil tajriba')
        self.assertContains(r, 'Barber Academy 2020')
        self.assertContains(r, '+998901234567')
        self.assertContains(r, 'shop-map')
        self.assertContains(r, '<video')
        self.assertContains(r, '41.275000')

    def test_profile_edit_and_delete_video(self):
        self.register_barber()
        p = Profile.objects.get(user__email='ali@example.com')
        r = self.client.get(reverse('barber_profile'))
        self.assertContains(r, 'map-canvas')
        self.assertContains(r, '41.275')
        v = p.videos.first()
        self.client.post(reverse('delete_portfolio_video', args=[v.pk]))
        self.assertEqual(p.videos.count(), 0)
        # boshqa sartarosh videosini o'chira olmaydi
        self.assertEqual(self.client.post(reverse('delete_portfolio_video', args=[999])).status_code, 404)


class HasDetailsTests(TestCase):
    def test_has_details(self):
        u = User.objects.create_user('b', 'b@x.com', 'pw')
        p = Profile.objects.create(user=u, role='barber', full_name='Ali', phone='+998')
        self.assertFalse(p.has_details)
        p.address = 'Chilonzor'
        self.assertTrue(p.has_details)
        p.address, p.latitude, p.longitude = '', 41.2, 69.2
        self.assertTrue(p.has_details)
