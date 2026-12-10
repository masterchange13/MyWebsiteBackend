import json
import hashlib
import re
from django.db import transaction
from django.views.decorators.http import require_http_methods
from users.access import current_user
from users.models.user_model import User
from website_admin.access import reply
from .models import UserAppearance, UserTheme


CHOICES = {
    'theme': {'cyber', 'aurora', 'sunset', 'forest', 'midnightGold', 'berry', 'ice'},
    'density': {'compact', 'balanced', 'spacious'},
    'surface_style': {'glass', 'solid', 'outline'},
    'corner_style': {'sharp', 'soft', 'rounded'},
    'font_scale': {'compact', 'normal', 'large'},
}
COLORS = {'accent_color', 'background_color', 'text_color'}


def validated_settings(value):
    if not isinstance(value, dict) or set(value) != set(CHOICES) | COLORS | {'show_petals'}:
        raise ValueError()
    for key, options in CHOICES.items():
        if not isinstance(value[key], str) or value[key] not in options:
            raise ValueError()
    if type(value['show_petals']) is not bool:
        raise ValueError()
    for key in COLORS:
        if not isinstance(value[key], str) or (value[key] and not re.fullmatch(r'#[0-9a-fA-F]{6}', value[key])):
            raise ValueError()
    return {key: item.lower() if key in COLORS else item for key, item in value.items()}


def palette_settings(settings):
    return {key: settings[key] for key in ['theme', 'accent_color', 'background_color', 'text_color']}


def serialize(item, user):
    return {'settings': item.settings if item else {}, 'version': item.version if item else 0,
            'themes': list(UserTheme.objects.filter(user=user).values('id', 'name', 'palette'))}


def archive_theme(user, settings, name=''):
    if not any(settings[key] for key in COLORS) and not name:
        return None
    palette = palette_settings(settings)
    fingerprint = hashlib.sha256(json.dumps(palette, sort_keys=True).encode()).hexdigest()
    existing = UserTheme.objects.filter(user=user, fingerprint=fingerprint).first()
    if existing:
        return existing
    if not name:
        prefix = 'My theme' if user.language == 'en' else '我的主题'
        number = 1
        while UserTheme.objects.filter(user=user, name=f'{prefix} {number}').exists():
            number += 1
        name = f'{prefix} {number}'
    if UserTheme.objects.filter(user=user, name=name).exists():
        return False
    return UserTheme.objects.create(user=user, name=name, palette=palette, fingerprint=fingerprint)


@require_http_methods(['GET', 'POST', 'DELETE'])
def appearance(request):
    user = current_user(request.session)
    if not user:
        return reply(code=401, message='请先登录后再操作。')
    if request.method == 'GET':
        return reply(serialize(UserAppearance.objects.filter(user=user).first(), user))
    try:
        if len(request.body) > 8000:
            raise ValueError()
        data = json.loads(request.body or '{}')
        allowed = {'version', 'settings'} if request.method == 'POST' else {'version'}
        if not isinstance(data, dict) or set(data) - allowed - ({'theme_name'} if request.method == 'POST' else set()) or not allowed <= set(data) or type(data.get('version')) is not int or data['version'] < 0:
            raise ValueError()
        name = data.get('theme_name', '')
        if not isinstance(name, str) or len(name.strip()) > 60 or any(ord(c) < 32 for c in name):
            raise ValueError()
        name = name.strip()
        settings = validated_settings(data['settings']) if request.method == 'POST' else {}
    except (ValueError, TypeError, UnicodeError):
        return reply(code=400, message='样式配置格式不正确，请检查选项和颜色值。')
    with transaction.atomic():
        # Lock the account too, so first-time saves and resets serialize across processes.
        user = User.objects.select_for_update().get(pk=user.pk)
        item = UserAppearance.objects.filter(user=user).first()
        if data['version'] != (item.version if item else 0):
            return reply(code=409, message='样式已在其他页面更新，请重新加载后再保存。')
        if settings and archive_theme(user, settings, name) is False:
            return reply(code=409, message='该主题名称已存在，请换一个名称。')
        if item is None:
            item = UserAppearance(user=user)
        item.settings = settings
        item.version += 1
        item.save()
        return reply(serialize(item, user), message='个人样式已保存。' if settings else '已恢复站点默认样式。')


@require_http_methods(['DELETE'])
def delete_theme(request, theme_id):
    user = current_user(request.session)
    if not user:
        return reply(code=401, message='请先登录后再操作。')
    try:
        if len(request.body) > 1000:
            raise ValueError()
        data = json.loads(request.body or '{}')
        if not isinstance(data, dict) or set(data) != {'version'} or type(data.get('version')) is not int or data['version'] < 0:
            raise ValueError()
    except (ValueError, TypeError, UnicodeError):
        return reply(code=400, message='样式配置格式不正确，请检查选项和颜色值。')
    with transaction.atomic():
        User.objects.select_for_update().get(pk=user.pk)
        theme = UserTheme.objects.filter(pk=theme_id, user=user).first()
        if not theme:
            return reply(code=404, message='个人主题不存在。')
        item = UserAppearance.objects.filter(user=user).first()
        if data['version'] != (item.version if item else 0):
            return reply(code=409, message='样式已在其他页面更新，请重新加载后再保存。')
        theme.delete()
        if item is None:
            item = UserAppearance(user=user)
        item.version += 1
        item.save()
        return reply(serialize(item, user), message='个人主题已删除。')
