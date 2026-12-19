from django.conf import settings
from django.db import models


class Profile(models.Model):
    ROLE_BARBER = 'barber'
    ROLE_CLIENT = 'client'
    ROLE_CHOICES = [
        (ROLE_BARBER, 'Sartarosh'),
        (ROLE_CLIENT, 'Mijoz'),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    full_name = models.CharField(max_length=120, blank=True, verbose_name='Ism')
    phone = models.CharField(max_length=30, blank=True, verbose_name='Telefon raqami')
    shop_name = models.CharField(max_length=120, blank=True, verbose_name='Sartaroshxona nomi')
    address = models.CharField(max_length=200, blank=True, verbose_name='Manzil')
    photo = models.ImageField(upload_to='profiles/', blank=True, verbose_name='Profil rasmi')
    experience_years = models.PositiveSmallIntegerField(
        null=True, blank=True, verbose_name='Ish tajribasi (yil)'
    )
    bio = models.TextField(blank=True, verbose_name='O‘zim haqimda')
    diplomas = models.TextField(blank=True, verbose_name='Diplom va sertifikatlar')
    latitude = models.FloatField(null=True, blank=True, verbose_name='Kenglik')
    longitude = models.FloatField(null=True, blank=True, verbose_name='Uzunlik')

    def __str__(self):
        return f'{self.user} ({self.get_role_display()})'

    @property
    def is_barber(self):
        return self.role == self.ROLE_BARBER

    @property
    def is_client(self):
        return self.role == self.ROLE_CLIENT

    @property
    def display_name(self):
        """Mijozlarga ko'rinadigan ism-familiya (email hech qachon ko'rsatilmaydi)."""
        return self.full_name or 'Sartarosh'

    @property
    def display_shop(self):
        return self.shop_name or self.display_name

    @property
    def has_location(self):
        return self.latitude is not None and self.longitude is not None

    @property
    def has_details(self):
        """Asosiy ma'lumotlar (ism, telefon, manzil yoki xarita joyi) kiritilganmi."""
        return bool(self.full_name.strip() and self.phone.strip() and (self.address.strip() or self.has_location))

    @property
    def is_complete(self):
        return bool(self.full_name.strip())


class PortfolioPhoto(models.Model):
    KIND_WORK = 'work'
    KIND_DIPLOMA = 'diploma'
    KIND_CHOICES = [
        (KIND_WORK, 'Qilgan ishim'),
        (KIND_DIPLOMA, 'Diplom / sertifikat'),
    ]

    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='photos')
    kind = models.CharField(max_length=10, choices=KIND_CHOICES, default=KIND_WORK)
    image = models.ImageField(upload_to='portfolio/')
    caption = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class PortfolioVideo(models.Model):
    """Sartaroshning qilgan ishlari videosi."""
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='videos')
    video = models.FileField(upload_to='videos/')
    caption = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
