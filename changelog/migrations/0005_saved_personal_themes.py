from datetime import date
from django.db import migrations


def seed(apps, schema_editor):
    apps.get_model('changelog', 'Release').objects.using(schema_editor.connection.alias).get_or_create(
        version='2026.12.10-02', defaults={
            'title': '新增个人主题库并完善按钮预览', 'title_en': 'Personal theme library and interactive preview',
            'content': '自定义配色保存后作为独立主题加入“我的主题”，支持命名、多套配色切换和删除。相同配色重复保存时复用已有主题。\n已有账号的自定义配色自动保留到个人主题库，恢复站点默认不会清空主题库。\n示例按钮现在提供点击提示和次数反馈，用于实际体验当前按钮配色。',
            'content_en': 'Saved custom palettes now appear as named entries in My themes, with multiple palettes available for selection and deletion. Saving the same palette again reuses its existing entry.\nExisting custom colors are preserved in the personal library; restoring site defaults retains saved themes.\nThe example button now responds with a notification and click count so you can try the current button colors.',
            'release_date': date(2026, 12, 10), 'kind': 'added', 'is_published': True,
        })


class Migration(migrations.Migration):
    dependencies = [('changelog', '0004_theme_switch_fix'), ('config', '0005_usertheme')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
