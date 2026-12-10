from datetime import date
from django.db import migrations


def seed(apps, schema_editor):
    apps.get_model('changelog', 'Release').objects.using(schema_editor.connection.alias).get_or_create(
        version='2026.12.10-03', defaults={
            'title': '主题点击后直接切换并自动保存', 'title_en': 'Switch themes and save with one click',
            'content': '点击预设主题或个人主题卡片后立即应用配色，并自动保存到账号，无需再次点击保存。\n仅切换主题后离开页面不再询问是否保存。手动调整配色、字号和布局时继续使用预览与保存流程；切换主题不会顺带提交这些未保存的阅读设置。\n自动保存失败时恢复原来的样式并显示错误提示。',
            'content_en': 'Selecting a preset or personal theme now applies its palette immediately and saves it to your account without an extra save action.\nLeaving after a theme-only switch no longer asks about unsaved changes. Manual color, font size and layout edits retain the preview-and-save workflow; theme switching does not silently commit unsaved reading preferences.\nFailed automatic saves restore the previous appearance and display an error.',
            'release_date': date(2026, 12, 10), 'kind': 'improved', 'is_published': True,
        })


class Migration(migrations.Migration):
    dependencies = [('changelog', '0005_saved_personal_themes')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
