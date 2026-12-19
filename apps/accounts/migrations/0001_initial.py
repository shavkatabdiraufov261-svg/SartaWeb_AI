from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def existing_users_are_barbers(apps, schema_editor):
    """Sayt oldin faqat sartaroshlar uchun edi — mavjud foydalanuvchilar sartarosh bo'ladi."""
    User = apps.get_model(*settings.AUTH_USER_MODEL.split('.'))
    Profile = apps.get_model('accounts', 'Profile')
    for user in User.objects.all():
        Profile.objects.get_or_create(user=user, defaults={'role': 'barber'})


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Profile',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('role', models.CharField(choices=[('barber', 'Sartarosh'), ('client', 'Mijoz')], max_length=10)),
                ('full_name', models.CharField(blank=True, max_length=120, verbose_name='Ism')),
                ('phone', models.CharField(blank=True, max_length=30, verbose_name='Telefon raqami')),
                ('shop_name', models.CharField(blank=True, max_length=120, verbose_name='Sartaroshxona nomi')),
                ('address', models.CharField(blank=True, max_length=200, verbose_name='Manzil')),
                ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='profile', to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.RunPython(existing_users_are_barbers, migrations.RunPython.noop),
    ]
