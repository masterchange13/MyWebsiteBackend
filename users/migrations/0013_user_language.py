from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('users', '0012_user_avatar')]
    operations = [migrations.AddField(model_name='user', name='language', field=models.CharField(max_length=5, choices=[('zh-CN', '简体中文'), ('en', 'English')], default='zh-CN'))]
