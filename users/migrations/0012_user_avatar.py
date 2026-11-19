from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('users', '0011_user_is_advanced')]
    operations = [migrations.AddField(model_name='user', name='avatar', field=models.CharField(max_length=64, blank=True, default=''))]
