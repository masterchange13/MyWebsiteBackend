from datetime import date
from django.db import migrations


def seed(apps, schema_editor):
    apps.get_model('changelog', 'Release').objects.using(schema_editor.connection.alias).get_or_create(
        version='2026.12.09-03', defaults={
            'title': '新增按账号保存的个性化样式', 'title_en': 'Personal appearance saved to your account',
            'content': '所有登录用户可配置主题、布局密度、面板风格、圆角、字号和背景动效，并自定义强调色、背景色和文字颜色。\n支持即时预览、手动保存、取消预览和恢复站点默认样式。配置保存在账号数据库中，登录后自动加载；保存时检查版本，避免覆盖其他页面的修改。\n管理端继续维护全站默认外观。',
            'content_en': 'All signed-in users can choose a theme, density, panel style, corners, font size and background effects, with custom accent, background and text colors.\nIncludes live preview, explicit saving, discarding changes and restoring site defaults. Settings are stored per account and loaded after sign-in; version checks prevent overwriting changes saved elsewhere.\nAdministrators continue to manage the site-wide defaults.',
            'release_date': date(2026, 12, 9), 'kind': 'added', 'is_published': True,
        })


class Migration(migrations.Migration):
    dependencies = [('changelog', '0002_initial_releases'), ('config', '0004_userappearance')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
