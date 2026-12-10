import hashlib
import json
from django.db import migrations, models
import django.db.models.deletion


def preserve_existing_colors(apps, schema_editor):
    Appearance = apps.get_model('config', 'UserAppearance')
    Theme = apps.get_model('config', 'UserTheme')
    database = schema_editor.connection.alias
    for entry in Appearance.objects.using(database).select_related('user').iterator():
        settings = entry.settings
        if not isinstance(settings, dict) or not any(settings.get(key) for key in ['accent_color', 'background_color', 'text_color']):
            continue
        palette = {key: settings.get(key, 'cyber' if key == 'theme' else '') for key in ['theme', 'accent_color', 'background_color', 'text_color']}
        for key in ['accent_color', 'background_color', 'text_color']:
            if isinstance(palette[key], str):
                palette[key] = palette[key].lower()
        fingerprint = hashlib.sha256(json.dumps(palette, sort_keys=True).encode()).hexdigest()
        Theme.objects.using(database).get_or_create(user_id=entry.user_id, fingerprint=fingerprint, defaults={
            'name': 'My theme 1' if entry.user.language == 'en' else '我的主题 1', 'palette': palette,
        })


class Migration(migrations.Migration):
    dependencies = [('config', '0004_userappearance')]
    operations = [migrations.CreateModel(name='UserTheme', fields=[
        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
        ('name', models.CharField(max_length=60)), ('palette', models.JSONField(default=dict)),
        ('fingerprint', models.CharField(max_length=64)), ('created_at', models.DateTimeField(auto_now_add=True)),
        ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='appearance_themes', to='users.user')),
    ], options={'ordering': ['-pk'], 'constraints': [
        models.UniqueConstraint(fields=('user', 'name'), name='appearance_theme_user_name'),
        models.UniqueConstraint(fields=('user', 'fingerprint'), name='appearance_theme_user_palette'),
    ]}), migrations.RunPython(preserve_existing_colors, migrations.RunPython.noop)]
