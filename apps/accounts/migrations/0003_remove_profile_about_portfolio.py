from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [('accounts', '0002_profile_about_portfolio')]

    operations = [
        migrations.DeleteModel(name='PortfolioPhoto'),
        migrations.RemoveField(model_name='profile', name='photo'),
        migrations.RemoveField(model_name='profile', name='experience_years'),
        migrations.RemoveField(model_name='profile', name='bio'),
        migrations.RemoveField(model_name='profile', name='diplomas'),
    ]
