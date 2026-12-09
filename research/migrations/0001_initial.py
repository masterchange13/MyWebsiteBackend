from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('users', '0013_user_language')]
    operations = [
        migrations.CreateModel(name='ResearchEntry', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('kind', models.CharField(max_length=16, choices=[('paper', '论文阅读'), ('plan', '研究计划'), ('experiment', '实验记录')])),
            ('title', models.CharField(max_length=200)),
            ('status', models.CharField(default='todo', max_length=10, choices=[('todo', '待开始'), ('doing', '进行中'), ('done', '已完成')])),
            ('fields', models.JSONField(default=dict)), ('due_date', models.DateField(blank=True, null=True)),
            ('version', models.PositiveIntegerField(default=1)), ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='research_entries', to='users.user')),
        ], options={'ordering': ['-updated_at', '-pk']}),
        migrations.CreateModel(name='ResearchProgress', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('lesson', models.CharField(max_length=40)), ('completed_at', models.DateTimeField(auto_now_add=True)),
            ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='research_progress', to='users.user')),
        ], options={'constraints': [models.UniqueConstraint(fields=('user', 'lesson'), name='research_user_lesson_unique')]}),
    ]
