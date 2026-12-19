from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('orders', '0002_order_owner'),
    ]

    operations = [
        migrations.CreateModel(
            name='Debt',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('customer_name', models.CharField(max_length=255, verbose_name='Mijoz ismi')),
                ('phone', models.CharField(blank=True, max_length=30, verbose_name='Telefon raqami')),
                ('amount', models.DecimalField(decimal_places=2, max_digits=12, verbose_name='Qarz summasi')),
                ('description', models.TextField(blank=True, verbose_name='Izoh')),
                ('due_date', models.DateField(blank=True, null=True, verbose_name='Qaytarish sanasi')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('is_paid', models.BooleanField(default=False, verbose_name='To‘langan')),
                ('owner', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='debts', to=settings.AUTH_USER_MODEL)),
            ],
            options={'ordering': ['is_paid', '-created_at']},
        ),
    ]
