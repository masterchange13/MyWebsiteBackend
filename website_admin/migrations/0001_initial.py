from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('users', '0013_user_language')]
    operations = [migrations.CreateModel(name='AuditLog', fields=[
        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
        ('actor_name', models.CharField(max_length=255)),
        ('resource', models.CharField(max_length=40)),
        ('object_id', models.CharField(blank=True, max_length=64)),
        ('object_label', models.CharField(blank=True, max_length=255)),
        ('action', models.CharField(max_length=20)),
        ('fields', models.JSONField(default=list)),
        ('created_at', models.DateTimeField(auto_now_add=True)),
        ('actor', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, to='users.user')),
    ], options={'ordering': ['-created_at', '-pk']})]
