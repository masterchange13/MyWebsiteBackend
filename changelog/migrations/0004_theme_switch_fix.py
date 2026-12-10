from datetime import date
from django.db import migrations


def seed(apps, schema_editor):
    apps.get_model('changelog', 'Release').objects.using(schema_editor.connection.alias).get_or_create(
        version='2026.12.10-01', defaults={
            'title': '修复自定义配色后的主题切换', 'title_en': 'Fixed preset switching after custom colors',
            'content': '修复自定义强调色、背景色和文字颜色持续覆盖预设主题，导致切换主题后外观看起来不变的问题。\n点击预设主题时恢复完整主题配色，保留字号、布局和动效设置；新增“恢复当前主题配色”按钮。\n切换后可即时预览，点击保存后同步到账号；取消预览可恢复之前已保存的样式。',
            'content_en': 'Fixed custom accent, background and text colors continuing to override a newly selected preset.\nSelecting a preset now restores its full palette while keeping font size, layout and animation preferences. Added a button to restore the current theme palette.\nChanges preview immediately and sync to the account when saved. Discarding the preview restores the previously saved appearance.',
            'release_date': date(2026, 12, 10), 'kind': 'fixed', 'is_published': True,
        })


class Migration(migrations.Migration):
    dependencies = [('changelog', '0003_personal_appearance')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
