from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('orders', '0003_debt'),
    ]

    operations = [
        migrations.AddField(
            model_name='order',
            name='end_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
