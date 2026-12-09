import json
import re
from django.db import transaction
from django.views.decorators.http import require_http_methods
from users.access import current_user
from users.models.user_model import User
from website_admin.access import reply
from .models import UserAppearance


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


def serialize(item):
    return {'settings': item.settings if item else {}, 'version': item.version if item else 0}


@require_http_methods(['GET', 'POST', 'DELETE'])
def appearance(request):
    user = current_user(request.session)
    if not user:
        return reply(code=401, message='请先登录后再操作。')
    if request.method == 'GET':
        return reply(serialize(UserAppearance.objects.filter(user=user).first()))
    try:
        if len(request.body) > 8000:
            raise ValueError()
        data = json.loads(request.body or '{}')
        allowed = {'version', 'settings'} if request.method == 'POST' else {'version'}
        if not isinstance(data, dict) or set(data) != allowed or type(data.get('version')) is not int or data['version'] < 0:
            raise ValueError()
        settings = validated_settings(data['settings']) if request.method == 'POST' else {}
    except (ValueError, TypeError, UnicodeError):
        return reply(code=400, message='样式配置格式不正确，请检查选项和颜色值。')
    with transaction.atomic():
        # Lock the account too, so first-time saves and resets serialize across processes.
        User.objects.select_for_update().get(pk=user.pk)
        item = UserAppearance.objects.filter(user=user).first()
        if data['version'] != (item.version if item else 0):
            return reply(code=409, message='样式已在其他页面更新，请重新加载后再保存。')
        if item is None:
            item = UserAppearance(user=user)
        item.settings = settings
        item.version += 1
        item.save()
        return reply(serialize(item), message='个人样式已保存。' if settings else '已恢复站点默认样式。')
