import json
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db.models import Count, Q
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from users.access import current_user
from .models import Installation, Plugin

CATEGORIES = {'productivity': '效率工具', 'traditional': '传统文化', 'learning': '学习', 'media': '媒体', 'other': '其他'}


def reply(data=None, code=200, message='success'):
    response = JsonResponse({'code': code, 'message': message, 'data': data or {}}, status=code)
    response['Cache-Control'] = 'no-store'
    return response


def serialize(plugin, user, installed):
    can_install = plugin.is_published and (not plugin.requires_advanced or user.is_advanced)
    can_use = can_install and plugin.pk in installed
    return {
        'id': plugin.pk, 'name': plugin.name, 'description': plugin.description,
        'category': plugin.category, 'is_builtin': plugin.is_builtin,
        'is_published': plugin.is_published, 'requires_advanced': plugin.requires_advanced,
        'target': plugin.target if can_use or plugin.author_id == user.pk else '', 'can_use': can_use,
        'can_install': can_install, 'builtin_route': plugin.target if plugin.is_builtin else '',
        'author': plugin.author.username if plugin.author else ('本站' if plugin.is_builtin else '已注销用户'),
        'is_owner': plugin.author_id == user.pk and not plugin.is_builtin,
        'installed': plugin.pk in installed,
        'install_count': plugin.install_count if hasattr(plugin, 'install_count') else plugin.installations.count(),
    }


def payload(request):
    if len(request.body) > 16000:
        raise ValueError('内容过长。')
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeError):
        raise ValueError('请提交有效 JSON。')
    if not isinstance(data, dict):
        raise ValueError('插件信息格式不正确。')
    fields = {}
    for key, limit in [('name', 80), ('description', 2000), ('target', 1000)]:
        value = data.get(key)
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
            raise ValueError(f'{key} 必填且长度不能超过 {limit}。')
        fields[key] = value.strip()
    if data.get('category') not in CATEGORIES:
        raise ValueError('请选择有效分类。')
    fields['category'] = data['category']
    try:
        URLValidator(schemes=['http', 'https'])(fields['target'])
        url = urlsplit(fields['target'])
        if url.username or url.password:
            raise ValidationError('URL must not contain credentials')
    except (ValidationError, ValueError):
        raise ValueError('网页工具地址必须是有效的 HTTP/HTTPS 网址，且不能包含账号密码。')
    if any(ord(c) < 32 for c in fields['target']):
        raise ValueError('网址不能包含控制字符。')
    fields['is_published'] = data.get('is_published', True) is True
    return fields


@require_http_methods(['GET', 'POST'])
def catalog(request):
    user = current_user(request.session)
    if not user:
        return reply(code=401, message='请先登录插件市场。')
    if request.method == 'POST':
        try:
            fields = payload(request)
        except ValueError as error:
            return reply(code=400, message=str(error))
        plugin = Plugin.objects.create(author=user, **fields)
        return reply(serialize(plugin, user, set()), code=201, message='插件已发布' if plugin.is_published else '草稿已保存')
    installed = set(Installation.objects.filter(user=user).values_list('plugin_id', flat=True))
    mode = request.GET.get('mode', 'market')
    items = Plugin.objects.select_related('author').annotate(install_count=Count('installations'))
    if mode == 'mine':
        items = items.filter(author=user, is_builtin=False)
    elif mode == 'installed':
        items = items.filter(pk__in=installed)
    else:
        items = items.filter(is_published=True)
    query = request.GET.get('q', '').strip()[:120]
    category = request.GET.get('category')
    if query:
        # Built-in routes provide stable English search terms alongside Chinese names.
        routes = ['/timer', '/calculator', '/decision', '/timetable', '/qiMen', '/calligraphy', '/sealCarving', '/ebooks', '/agent', '/email', '/terminal', '/video']
        aliases = {'/qiMen': 'qimen dunjia', '/agent': 'ai assistant', '/video': 'camera', '/decision': 'decision helper', '/terminal': 'server terminal', '/sealCarving': 'seal carving'}
        normalized = query.casefold().replace(' ', '')
        matching_routes = [route for route in routes if normalized in (route + aliases.get(route, '')).casefold().replace(' ', '')]
        items = items.filter(Q(name__icontains=query) | Q(description__icontains=query) | Q(is_builtin=True, target__in=matching_routes))
    if category in CATEGORIES:
        items = items.filter(category=category)
    try:
        page = max(1, int(request.GET.get('page', 1)))
    except ValueError:
        page = 1
    total = items.count()
    return reply({'items': [serialize(p, user, installed) for p in items[(page - 1) * 24:page * 24]], 'total': total, 'page': page, 'categories': CATEGORIES})


@require_http_methods(['GET'])
def access(request):
    user = current_user(request.session)
    if not user:
        return reply(code=401, message='请先登录。')
    installed = set(Installation.objects.filter(user=user).values_list('plugin_id', flat=True))
    return reply({'items': [serialize(plugin, user, installed) for plugin in Plugin.objects.filter(is_builtin=True).select_related('author')]})


@require_http_methods(['GET', 'PATCH', 'DELETE'])
def detail(request, plugin_id):
    user = current_user(request.session)
    if not user:
        return reply(code=401, message='请先登录。')
    plugin = Plugin.objects.select_related('author').filter(pk=plugin_id).first()
    if not plugin or (not plugin.is_published and plugin.author_id != user.pk):
        return reply(code=404, message='插件不存在或已下架。')
    if request.method == 'GET':
        installed = set(Installation.objects.filter(user=user, plugin=plugin).values_list('plugin_id', flat=True))
        return reply(serialize(plugin, user, installed))
    if plugin.is_builtin or plugin.author_id != user.pk:
        return reply(code=403, message='只能修改自己发布的网页插件。')
    if request.method == 'DELETE':
        plugin.is_published = False
        plugin.save(update_fields=['is_published', 'updated_at'])
        return reply(message='插件已下架，已安装的用户将无法再从市场启动它。')
    try:
        fields = payload(request)
    except ValueError as error:
        return reply(code=400, message=str(error))
    for key, value in fields.items():
        setattr(plugin, key, value)
    plugin.save(update_fields=[*fields, 'updated_at'])
    installed = set(Installation.objects.filter(user=user, plugin=plugin).values_list('plugin_id', flat=True))
    return reply(serialize(plugin, user, installed))


@require_http_methods(['POST', 'DELETE'])
def install(request, plugin_id):
    user = current_user(request.session)
    if not user:
        return reply(code=401, message='请先登录。')
    plugin = Plugin.objects.filter(pk=plugin_id).first()
    if not plugin:
        return reply(code=404, message='插件不存在。')
    if request.method == 'DELETE':
        Installation.objects.filter(user=user, plugin=plugin).delete()
        if plugin.is_builtin and plugin.target == '/terminal':
            from django.core.cache import cache
            lease = cache.get(f'terminal-session:{user.pk}')
            if lease:
                cache.set(f'terminal-stop:{lease}', True, 65)
        return reply(message='已卸载')
    if not plugin.is_published:
        return reply(code=404, message='插件已下架。')
    if plugin.requires_advanced and not user.is_advanced:
        return reply(code=403, message='该工具仅限高级用户使用。')
    Installation.objects.get_or_create(user=user, plugin=plugin)
    return reply(message='已安装')
