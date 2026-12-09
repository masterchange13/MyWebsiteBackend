from django.db.models import Count
from config.models import Feedback
from document.models.document_model import Document
from document.models.comment_model import Comment
from plugins.models import Plugin
from changelog.models import Release
from users.models.user_model import User
from .models import AuditLog


def field(key, label, kind='text', required=False, choices=None, limit=None, create_only=False):
    return dict(key=key, label=label, type=kind, required=required, choices=choices or [], max_length=limit, create_only=create_only)


SPECS = {
    'releases': dict(model=Release, title='更新日志管理', search=['version', 'title', 'title_en', 'content', 'content_en'], create=True, delete=False,
        columns=[('id', '编号'), ('version', '版本号'), ('title', '中文标题'), ('kind', '变更类型'), ('release_date', '变更日期'), ('is_published', '已发布')],
        fields=[field('version', '版本号', required=True, limit=60), field('release_date', '变更日期', 'date', True),
                field('kind', '变更类型', 'select', choices=[['added', '新增'], ['improved', '优化'], ['fixed', '修复'], ['security', '安全']]),
                field('title', '中文标题', required=True, limit=200), field('title_en', '英文标题', limit=200),
                field('content', '中文变更内容', 'textarea', True, limit=30000), field('content_en', '英文变更内容', 'textarea', limit=30000),
                field('is_published', '已发布', 'boolean')]),
    'users': dict(model=User, title='用户管理', search=['username', 'email'], create=True, delete=False,
        columns=[('id', '编号'), ('username', '用户名'), ('email', '邮箱'), ('is_advanced', '高级用户'), ('language', '语言'), ('created_time', '创建时间')],
        fields=[field('username', '用户名', required=True, limit=255, create_only=True), field('email', '邮箱', 'email', True, limit=254),
                field('is_advanced', '高级用户', 'boolean'), field('language', '语言', 'select', choices=[['zh-CN', '简体中文'], ['en', 'English']]),
                field('new_password', '新密码', 'password', limit=128)]),
    'plugins': dict(model=Plugin, title='插件管理', search=['name', 'description'], create=False, delete=True,
        columns=[('id', '编号'), ('name', '插件名称'), ('category', '分类'), ('is_builtin', '内置'), ('is_published', '已发布'), ('requires_advanced', '高级用户工具'), ('install_count', '安装人数')],
        fields=[field('name', '插件名称', required=True, limit=80), field('description', '功能介绍', 'textarea', True, limit=2000),
                field('category', '分类', 'select', choices=[['productivity', '效率工具'], ['traditional', '传统文化'], ['learning', '学习'], ['media', '媒体'], ['other', '其他']]),
                field('target', '工具地址', required=True, limit=1000), field('is_published', '已发布', 'boolean'), field('requires_advanced', '高级用户工具', 'boolean')]),
    'documents': dict(model=Document, title='文章管理', search=['title', 'author'], create=True, delete=True,
        columns=[('id', '编号'), ('title', '标题'), ('author', '作者'), ('is_public', '公开'), ('update_time', '更新时间')],
        fields=[field('title', '标题', required=True, limit=100), field('content', '正文', 'textarea', True, limit=1000000), field('is_public', '公开', 'boolean')]),
    'comments': dict(model=Comment, title='评论管理', search=['author', 'content'], create=False, delete=True,
        columns=[('id', '编号'), ('document_id', '文章编号'), ('author', '作者'), ('content', '内容'), ('created_time', '创建时间')],
        fields=[field('content', '内容', 'textarea', True, limit=10000)]),
    'feedback': dict(model=Feedback, title='反馈管理', search=['title', 'content', 'user__username'], create=False, delete=True,
        columns=[('id', '编号'), ('title', '标题'), ('username', '用户名'), ('status', '处理状态'), ('reply', '回复'), ('created_time', '创建时间')],
        fields=[field('status', '处理状态', 'select', choices=[['new', '新提交'], ['processing', '处理中'], ['done', '已完成']]), field('reply', '回复', 'textarea', limit=20000)]),
    'audit': dict(model=AuditLog, title='操作日志', search=['actor_name', 'object_label', 'resource'], create=False, delete=False,
        columns=[('id', '编号'), ('actor_name', '操作人'), ('resource', '数据类型'), ('object_id', '记录编号'), ('object_label', '记录名称'), ('action', '操作'), ('fields', '变更字段'), ('created_at', '操作时间')], fields=[]),
}


def queryset(resource):
    items = SPECS[resource]['model'].objects.all()
    if resource == 'releases':
        return items.order_by('-release_date', '-pk')
    if resource == 'plugins':
        items = items.annotate(install_count=Count('installations'))
    if resource == 'feedback':
        items = items.select_related('user')
    return items.order_by('-pk')


def serialize(resource, item, detail=False):
    spec = SPECS[resource]
    keys = {key for key, _ in spec['columns']}
    if detail:
        keys |= {field['key'] for field in spec['fields'] if field['key'] != 'new_password'}
    data = {}
    for key in keys:
        if key == 'username' and resource == 'feedback':
            value = item.user.username if item.user else ''
        else:
            value = getattr(item, key, '')
        if hasattr(value, 'isoformat'):
            value = value.isoformat()
        if not detail and isinstance(value, str):
            value = value[:180]
        data[key] = value
    data['can_delete'] = spec['delete'] and not (resource == 'plugins' and item.is_builtin)
    if detail and resource == 'feedback':
        data.update(content=item.content, contact=item.contact)
    if resource == 'plugins':
        data['is_builtin'] = item.is_builtin
    return data


def metadata(resource):
    spec = SPECS[resource]
    return dict(title=spec['title'], columns=[dict(key=key, label=label) for key, label in spec['columns']],
                fields=spec['fields'], can_create=spec['create'], can_edit=bool(spec['fields']))
