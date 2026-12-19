from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('accounts', '0001_initial')]

    operations = [
        migrations.AddField(model_name='profile', name='photo',
                            field=models.ImageField(blank=True, upload_to='profiles/', verbose_name='Profil rasmi')),
        migrations.AddField(model_name='profile', name='experience_years',
                            field=models.PositiveSmallIntegerField(blank=True, null=True, verbose_name='Ish tajribasi (yil)')),
        migrations.AddField(model_name='profile', name='bio',
                            field=models.TextField(blank=True, verbose_name='O‘zim haqimda')),
        migrations.AddField(model_name='profile', name='diplomas',
                            field=models.TextField(blank=True, verbose_name='Diplom va sertifikatlar')),
        migrations.CreateModel(
            name='PortfolioPhoto',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('kind', models.CharField(choices=[('work', 'Qilgan ishim'), ('diploma', 'Diplom / sertifikat')], default='work', max_length=10)),
                ('image', models.ImageField(upload_to='portfolio/')),
                ('caption', models.CharField(blank=True, max_length=120)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('profile', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='photos', to='accounts.profile')),
            ],
            options={'ordering': ['-created_at']},
        ),
    ]
