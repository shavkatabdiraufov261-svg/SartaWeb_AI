from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


def _display_name(user, fallback):
    """Boshqalarga ko'rinadigan ism. Email hech qachon ko'rsatilmaydi."""
    profile = getattr(user, 'profile', None)
    name = (profile.full_name if profile else '').strip()
    return name or fallback


class BarberReview(models.Model):
    """Mijozning sartaroshga bergan bahosi (1–5 yulduz) va izohi. Bir mijoz — bir sartaroshga bitta baho."""
    barber = models.ForeignKey('accounts.Profile', on_delete=models.CASCADE, related_name='reviews',
                               limit_choices_to={'role': 'barber'}, verbose_name='Sartarosh')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                               related_name='barber_reviews', verbose_name='Muallif')
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)],
                                              verbose_name='Yulduzcha')
    text = models.TextField(max_length=600, blank=True, verbose_name='Izoh')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        constraints = [models.UniqueConstraint(fields=['barber', 'author'], name='one_review_per_client_barber')]
        verbose_name = 'Sartarosh bahosi'
        verbose_name_plural = 'Sartarosh baholari'

    @property
    def author_name(self):
        return _display_name(self.author, 'Mijoz')

    def __str__(self):
        return f'{self.author_name} → {self.barber.display_name}: {self.rating}★'


class SiteComment(models.Model):
    """Sayt haqida umumiy izoh — sartarosh ham, mijoz ham yoza oladi."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name='site_comments', verbose_name='Muallif')
    text = models.TextField(max_length=500, verbose_name='Izoh')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Sayt izohi'
        verbose_name_plural = 'Sayt izohlari'

    @property
    def author_name(self):
        return _display_name(self.user, 'Foydalanuvchi')

    @property
    def author_role(self):
        profile = getattr(self.user, 'profile', None)
        return profile.get_role_display() if profile else ''

    def __str__(self):
        return f'{self.author_name}: {self.text[:40]}'
