from django.db import migrations

TOOLS = [
    ('计时器', '倒计时与秒表，切换页面后继续计时。', 'productivity', '/timer', False),
    ('计算器', '支持括号与四则运算的计算工具。', 'productivity', '/calculator', False),
    ('决策助手', '随机选择、掷骰子与日常决策记录。', 'productivity', '/decision', False),
    ('课表', '管理课程与每周安排。', 'productivity', '/timetable', False),
    ('奇门遁甲', '排盘与分析工具。', 'traditional', '/qiMen', False),
    ('书法学习', '入门课程、手写练习、学习进度和作品导出。', 'learning', '/calligraphy', False),
    ('篆刻学习', '学习章法与朱白文，设计印稿并导出。', 'learning', '/sealCarving', False),
    ('电子书', '上传与阅读 TXT、EPUB、PDF。', 'media', '/ebooks', False),
    ('AI 助手', '多轮对话助手。', 'productivity', '/agent', False),
    ('邮件', '发送邮件和附件。', 'productivity', '/email', False),
    ('服务器终端', '高级用户的服务器交互式命令行。', 'productivity', '/terminal', True),
    ('摄像头', '高级用户查看服务器摄像头。', 'media', '/video', True),
]


def seed(apps, schema_editor):
    Plugin = apps.get_model('plugins', 'Plugin')
    for name, description, category, target, advanced in TOOLS:
        Plugin.objects.using(schema_editor.connection.alias).get_or_create(
            is_builtin=True, target=target,
            defaults=dict(name=name, description=description, category=category, requires_advanced=advanced),
        )


class Migration(migrations.Migration):
    dependencies = [('plugins', '0001_initial')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
