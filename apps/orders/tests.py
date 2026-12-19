from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Profile

from .models import Customer, Debt, Order
from .services import free_slots

User = get_user_model()


def make_user(email, role, **profile):
    user = User.objects.create_user(username=email.split('@')[0], email=email, password='pass12345!')
    Profile.objects.create(user=user, role=role, **profile)
    return user


@override_settings(SUBSCRIPTION_ENFORCED=False)  # bu testlar obuna to'lovidan mustaqil
class TwoDashboardsTests(TestCase):
    def setUp(self):
        self.barber = make_user('b@x.uz', 'barber', shop_name='Sarta', full_name='Ali', phone='+998901')
        self.client_user = make_user('c@x.uz', 'client', full_name='Vali', phone='+998902')

    # --- bosh sahifa va kirish
    def test_landing_has_both_roles(self):
        r = self.client.get(reverse('home'))
        self.assertContains(r, reverse('barber_login'))
        self.assertContains(r, reverse('client_login'))

    def test_login_pages_render(self):
        for name in ('barber_login', 'client_login', 'barber_register', 'client_register'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_separate_logins(self):
        r = self.client.post(reverse('client_login'), {'email': 'b@x.uz', 'password': 'pass12345!'})
        self.assertEqual(r.status_code, 200)  # sartarosh hisobi mijoz kirishidan kira olmaydi
        self.assertContains(r, 'sartarosh hisobi')
        r = self.client.post(reverse('barber_login'), {'email': 'b@x.uz', 'password': 'pass12345!'})
        self.assertRedirects(r, reverse('barber_dashboard'))

    def test_register_roles(self):
        r = self.client.post(reverse('client_register'), {
            'email': 'n@x.uz', 'password1': 'Zxcv!2345qq', 'password2': 'Zxcv!2345qq',
            'full_name': 'Nodir', 'phone': '+998903'})
        self.assertRedirects(r, reverse('client_dashboard'))
        self.assertEqual(Profile.objects.get(user__email='n@x.uz').role, 'client')
        self.client.logout()
        r = self.client.post(reverse('barber_register'), {
            'email': 'm@x.uz', 'password1': 'Zxcv!2345qq', 'password2': 'Zxcv!2345qq',
            'shop_name': 'Yangi', 'full_name': 'Mirzo', 'phone': '+998904', 'address': 'Navoiy'})
        self.assertRedirects(r, reverse('barber_dashboard'))
        self.assertEqual(Profile.objects.get(user__email='m@x.uz').shop_name, 'Yangi')

    # --- kabinetlar bir-biridan himoyalangan
    def test_cabinets_isolated(self):
        self.client.force_login(self.client_user)
        for name in ('barber_dashboard', 'statistics', 'customers'):
            self.assertRedirects(self.client.get(reverse(name)), reverse('client_dashboard'), msg_prefix=name)
        self.client.force_login(self.barber)
        self.assertRedirects(self.client.get(reverse('client_dashboard')), reverse('barber_dashboard'))

    def test_anonymous_redirected_to_role_login(self):
        r = self.client.get(reverse('barber_dashboard'))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse('barber_login'), r.url)
        r = self.client.get(reverse('client_dashboard'))
        self.assertIn(reverse('client_login'), r.url)

    # --- mijoz: zakaz berish
    def _slot(self, service='Soch olish', days=1):
        day = (timezone.localdate() + timedelta(days=days))
        slots = free_slots(self.barber, day, 30)
        self.assertTrue(slots)
        return day, slots[0]

    def test_client_sees_shops_and_books(self):
        self.client.force_login(self.client_user)
        self.assertContains(self.client.get(reverse('client_dashboard')), 'Sarta')
        url = reverse('book_shop', args=[self.barber.profile.pk])
        day, slot = self._slot()
        page = self.client.get(url, {'service': 'Soch olish', 'date': day.isoformat()})
        self.assertContains(page, timezone.localtime(slot).strftime('%H:%M'))

        data = {'service': 'Soch olish', 'date': day.isoformat(), 'time': timezone.localtime(slot).strftime('%H:%M'),
                'name': 'Vali', 'phone': '+998902'}
        review = self.client.post(url, data)
        self.assertContains(review, 'Zakazni tasdiqlash')
        self.assertEqual(Order.objects.count(), 0)
        done = self.client.post(url, {**data, 'confirm': '1'})
        self.assertRedirects(done, reverse('client_dashboard'))
        order = Order.objects.get()
        self.assertEqual((order.owner, order.client, order.status), (self.barber, self.client_user, 'new'))
        self.assertTrue(Customer.objects.filter(owner=self.barber, phone='+998902').exists())
        self.assertContains(self.client.get(reverse('client_dashboard')), 'Tasdiq kutilmoqda')

        # shu vaqt endi band
        self.assertNotIn(slot, free_slots(self.barber, day, 30))
        again = self.client.post(url, {**data, 'confirm': '1'})
        self.assertEqual(again.status_code, 200)
        self.assertEqual(Order.objects.count(), 1)

    # --- sartarosh: yangi zakazni tasdiqlash / bekor qilish
    def test_barber_confirm_cancel(self):
        start = timezone.now() + timedelta(days=1)
        o1 = Order.objects.create(owner=self.barber, client=self.client_user, customer_name='Vali', barber_name='Ali',
                                  service='Soqol', scheduled_at=start, end_at=start + timedelta(minutes=20), status='new')
        o2 = Order.objects.create(owner=self.barber, client=self.client_user, customer_name='Vali2', barber_name='Ali',
                                  service='Soqol', scheduled_at=start + timedelta(hours=2),
                                  end_at=start + timedelta(hours=3), status='new')
        self.client.force_login(self.barber)
        self.assertContains(self.client.get(reverse('barber_dashboard')), 'Tasdiq kutilmoqda')
        self.client.post(reverse('confirm_order', args=[o1.pk]))
        self.client.post(reverse('cancel_order', args=[o2.pk]))
        o1.refresh_from_db(); o2.refresh_from_db()
        self.assertEqual((o1.status, o2.status), ('confirmed', 'cancelled'))

    def test_cancelled_order_frees_slot(self):
        day, slot = self._slot()
        o = Order.objects.create(owner=self.barber, customer_name='A', barber_name='B', service='Soch olish',
                                 scheduled_at=slot, end_at=slot + timedelta(minutes=30), status='confirmed')
        self.assertNotIn(slot, free_slots(self.barber, day, 30))
        o.status = 'cancelled'; o.save()
        self.assertIn(slot, free_slots(self.barber, day, 30))

    def test_other_barber_cannot_touch_order(self):
        other = make_user('o@x.uz', 'barber')
        start = timezone.now() + timedelta(days=1)
        o = Order.objects.create(owner=self.barber, customer_name='A', barber_name='B', service='S',
                                 scheduled_at=start, status='new')
        self.client.force_login(other)
        self.assertEqual(self.client.post(reverse('confirm_order', args=[o.pk])).status_code, 404)

    # --- mijozlar, qarzlar, statistika
    def test_customers_crud_and_stats(self):
        self.client.force_login(self.barber)
        r = self.client.post(reverse('add_customer'), {'name': 'Karim', 'phone': '+99890', 'note': ''})
        self.assertRedirects(r, reverse('customers'))
        c = Customer.objects.get(name='Karim')
        self.assertContains(self.client.get(reverse('customers')), 'Karim')
        self.client.post(reverse('edit_customer', args=[c.pk]), {'name': 'Karim2', 'phone': '+99890', 'note': 'x'})
        c.refresh_from_db(); self.assertEqual(c.name, 'Karim2')
        Debt.objects.create(owner=self.barber, customer_name='Karim2', phone='+99890', amount=50000)
        self.assertContains(self.client.get(reverse('customers')), '50')
        self.assertEqual(self.client.get(reverse('statistics')).status_code, 200)
        self.client.post(reverse('delete_customer', args=[c.pk]))
        self.assertFalse(Customer.objects.filter(pk=c.pk).exists())

    def test_debts_still_work(self):
        self.client.force_login(self.barber)
        r = self.client.post(reverse('add_debt'), {'customer_name': 'Z', 'phone': '', 'amount': '1000', 'description': '', 'due_date': ''})
        self.assertRedirects(r, reverse('barber_dashboard'))
        self.assertContains(self.client.get(reverse('barber_dashboard')), 'Jami qarzlar')

    def test_barber_adds_order_manually(self):
        self.client.force_login(self.barber)
        start = (timezone.localtime() + timedelta(days=2)).replace(hour=10, minute=0, second=0, microsecond=0)
        r = self.client.post(reverse('add_order'), {
            'customer_name': 'Qo‘lda', 'barber_name': 'Ali', 'service': 'Soch olish',
            'scheduled_at': start.strftime('%Y-%m-%dT%H:%M'),
            'end_at': (start + timedelta(minutes=30)).strftime('%Y-%m-%dT%H:%M')})
        self.assertRedirects(r, reverse('barber_dashboard'))
        self.assertEqual(Order.objects.get().status, 'confirmed')


@override_settings(SUBSCRIPTION_ENFORCED=False)  # bu testlar obuna to'lovidan mustaqil
class BarberProfileTests(TestCase):
    def setUp(self):
        self.barber = make_user('b@x.uz', 'barber', shop_name='Sarta')
        self.client_user = make_user('c@x.uz', 'client', full_name='Vali', phone='1')

    def test_clients_see_names_not_emails_and_hide_incomplete(self):
        self.client.force_login(self.client_user)
        page = self.client.get(reverse('client_dashboard'))
        self.assertNotContains(page, 'b@x.uz')
        self.assertNotContains(page, reverse('book_shop', args=[self.barber.profile.pk]))

        self.client.force_login(self.barber)
        self.assertContains(self.client.get(reverse('barber_dashboard')), 'Ismni kiritish')
        r = self.client.post(reverse('barber_profile'), {
            'full_name': 'Alibek Madaliyev', 'shop_name': 'Sarta', 'phone': '+998', 'address': 'Navoiy'})
        self.assertRedirects(r, reverse('barber_dashboard'))

        self.client.force_login(self.client_user)
        page = self.client.get(reverse('client_dashboard'))
        self.assertContains(page, 'Alibek Madaliyev')
        self.assertNotContains(page, 'b@x.uz')

    def test_clients_cannot_open_barber_profile(self):
        self.client.force_login(self.client_user)
        self.assertRedirects(self.client.get(reverse('barber_profile')), reverse('client_dashboard'))

    def test_barber_registration_saves_and_profile_remains_editable(self):
        response = self.client.post(reverse('barber_register'), {
            'email': 'register-barber@x.uz',
            'password1': 'Zxcv!2345qq',
            'password2': 'Zxcv!2345qq',
            'shop_name': 'Yangi Sarta',
            'full_name': 'Dilshod Karimov',
            'phone': '+998901234567',
            'address': 'Navoiy',
            'experience_years': 6,
            'bio': 'Klassik va zamonaviy soch turmaklari.',
            'diplomas': 'Barber diplom',
        })
        self.assertRedirects(response, reverse('barber_dashboard'))
        profile = Profile.objects.get(user__email='register-barber@x.uz')
        self.assertEqual(profile.experience_years, 6)
        self.assertEqual(profile.bio, 'Klassik va zamonaviy soch turmaklari.')
        self.assertEqual(profile.diplomas, 'Barber diplom')

        edit = self.client.post(reverse('barber_profile'), {
            'full_name': 'Dilshod Karimov',
            'shop_name': 'Yangilangan Sarta',
            'phone': '+998901234567',
            'address': 'Buxoro',
            'experience_years': 7,
            'bio': 'Yangilangan professional tavsif.',
            'diplomas': 'Yangilangan sertifikat',
        })
        self.assertRedirects(edit, reverse('barber_dashboard'))
        profile.refresh_from_db()
        self.assertEqual(profile.shop_name, 'Yangilangan Sarta')
        self.assertEqual(profile.experience_years, 7)

    def test_barber_profile_extra_info_is_visible_to_client(self):
        self.client.force_login(self.barber)
        response = self.client.post(reverse('barber_profile'), {
            'full_name': 'Alibek Madaliyev',
            'shop_name': 'Sarta Barber',
            'phone': '+998901112233',
            'address': 'Navoiy',
            'experience_years': 8,
            'bio': 'Erkak soch turmaklari va soqol turmaklash bo‘yicha mutaxassis.',
            'diplomas': 'Professional barber diplom\nXalqaro sertifikat',
        })
        self.assertRedirects(response, reverse('barber_dashboard'))

        self.client.force_login(self.client_user)
        response = self.client.get(reverse('shop_detail', args=[self.barber.profile.pk]))
        self.assertContains(response, 'Alibek Madaliyev')
        self.assertContains(response, '8 yil tajriba')
        self.assertContains(response, 'Professional barber diplom')
        self.assertContains(response, 'Erkak soch turmaklari')


@override_settings(SUBSCRIPTION_ENFORCED=False)  # bu testlar obuna to'lovidan mustaqil
class DebtOwnershipTests(TestCase):
    """Qarzlar zakazlar kabi bazada saqlanadi va har bir hisobda alohida bo'ladi."""

    def setUp(self):
        self.a = make_user('a@x.uz', 'barber', full_name='A')
        self.b = make_user('b2@x.uz', 'barber', full_name='B')

    def _add(self, user, name, amount):
        self.client.force_login(user)
        self.client.post(reverse('add_debt'), {'customer_name': name, 'phone': '+99890', 'amount': amount,
                                               'description': '', 'due_date': ''})

    def test_each_account_sees_only_own_debts(self):
        self._add(self.a, 'Aning qarzdori', '1000')
        self._add(self.b, 'Bning qarzdori', '2000')
        self.assertEqual(Debt.objects.count(), 2)
        self.assertEqual(Debt.objects.get(customer_name='Aning qarzdori').owner, self.a)

        self.client.force_login(self.a)
        page = self.client.get(reverse('barber_dashboard'))
        self.assertContains(page, 'Aning qarzdori')
        self.assertNotContains(page, 'Bning qarzdori')
        other = Debt.objects.get(owner=self.b)
        self.assertEqual(self.client.get(reverse('debt_detail', args=[other.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('delete_debt', args=[other.pk])).status_code, 404)
        self.assertTrue(Debt.objects.filter(pk=other.pk).exists())

    def test_empty_debts_show_single_empty_message(self):
        self.client.force_login(self.a)
        page = self.client.get(reverse('barber_dashboard'))
        self.assertContains(page, 'Qarzlar yo‘q')
        self.assertNotContains(page, 'Hech narsa topilmadi</b><span>Boshqa ism yoki raqam bilan urinib ko‘ring.</span></div>')
