from datetime import date
from django.db import migrations


def seed(apps, schema_editor):
    Release = apps.get_model('changelog', 'Release')
    entries = [
        dict(version='2026.12.09-01', title='新增研究生科研学习板块', title_en='Graduate research workspace',
             content='新增六个科研方法学习单元，支持保存学习进度。\n新增论文阅读笔记、研究计划和实验记录，支持标题搜索、状态筛选与 Markdown 导出。\n个人科研资料按账号保存，编辑时检查记录版本。支持中文、英文和手机布局。',
             content_en='Added six research-method learning units with saved progress.\nAdded paper notes, research plans and experiment logs with title search, status filters and Markdown export.\nPersonal research records are scoped to each account, with version checks when editing. Includes Chinese and English interfaces and a mobile layout.'),
        dict(version='2026.12.09-02', title='新增网站更新日志', title_en='Website changelog',
             content='新增按日期展示的网站更新日志，支持搜索和按变更类型筛选。\n高级用户可在管理后台新建、编辑、发布或撤回更新说明。\n发布前需要填写中文与英文说明，变更记录保存在数据库，管理操作写入操作日志。',
             content_en='Added a dated website changelog with search and change-type filters.\nAdvanced users can create, edit, publish or unpublish release notes in Administration.\nPublished notes require Chinese and English content. Records are stored in the database and management actions are audited.'),
    ]
    for entry in entries:
        Release.objects.using(schema_editor.connection.alias).get_or_create(version=entry['version'], defaults={**{key: value for key, value in entry.items() if key != 'version'}, 'release_date': date(2026, 12, 9), 'kind': 'added', 'is_published': True})


class Migration(migrations.Migration):
    dependencies = [('changelog', '0001_initial')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
