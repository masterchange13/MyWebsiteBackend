from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [migrations.CreateModel(
        name='Release',
        fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('version', models.CharField(max_length=60, unique=True)),
            ('title', models.CharField(max_length=200)),
            ('title_en', models.CharField(blank=True, max_length=200)),
            ('content', models.TextField(max_length=30000)),
            ('content_en', models.TextField(blank=True, max_length=30000)),
            ('kind', models.CharField(choices=[('added', '新增'), ('improved', '优化'), ('fixed', '修复'), ('security', '安全')], default='added', max_length=16)),
            ('release_date', models.DateField()),
            ('is_published', models.BooleanField(default=False)),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
        ], options={'ordering': ['-release_date', '-pk']},
    )]
