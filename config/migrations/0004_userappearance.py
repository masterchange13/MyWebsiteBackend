from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('config', '0003_websitesetting_style_fields'), ('users', '0013_user_language')]
    operations = [migrations.CreateModel(name='UserAppearance', fields=[
        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
        ('settings', models.JSONField(default=dict)),
        ('version', models.PositiveIntegerField(default=0)),
        ('updated_at', models.DateTimeField(auto_now=True)),
        ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='appearance', to='users.user')),
    ])]
