import json
from importlib import import_module
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.contrib.sessions.models import Session
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import IntegrityError, connection, transaction
from django.db.models import Q
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from users.models.user_model import User
from users.services.user_service import authenticate_credentials, start_session
from config.models import Feedback
from document.models.document_model import Document
from plugins.models import Plugin, Installation
from .access import advanced_required, reply
from .models import AuditLog
from .resources import SPECS, metadata, queryset, serialize


class InputError(Exception):
    def __init__(self, message, code=400):
        self.message, self.code = message, code


def read_payload(request):
    if len(request.body) > 2 * 1024 * 1024:
        raise InputError('提交内容过大。', 413)
    try:
        data = json.loads(request.body or '{}')
    except (ValueError, UnicodeError):
        raise InputError('请提交有效 JSON。')
    if not isinstance(data, dict):
        raise InputError('提交的信息格式不正确。')
    return data


def log_action(user, resource, item, action, fields):
    label = getattr(item, 'username', None) or getattr(item, 'title', None) or getattr(item, 'name', None) or str(item.pk)
    AuditLog.objects.create(actor=user, actor_name=user.username, resource=resource, object_id=str(item.pk),
                            object_label=str(label)[:255], action=action, fields=sorted(fields))


def locked_operator(request, all_users=False):
    if all_users:
        # Serialize account role changes, including two administrators demoting each other.
        users = list(User.objects.select_for_update().order_by('pk'))
        user = next((item for item in users if item.pk == request.operator.pk), None)
    else:
        user = User.objects.select_for_update().filter(pk=request.operator.pk).first()
    if not user or not user.is_advanced:
        raise InputError('管理端仅限高级用户使用。', 403)
    return user


def validated_fields(resource, data, creating):
    fields = {item['key']: item for item in SPECS[resource]['fields'] if creating or not item['create_only']}
    if set(data) - fields.keys():
        raise InputError('包含不允许修改的字段。')
    clean = {}
    for key, value in data.items():
        spec = fields[key]
        if spec['type'] == 'boolean':
            if not isinstance(value, bool):
                raise InputError('开关字段必须为布尔值。')
        else:
            if not isinstance(value, str):
                raise InputError('文本字段格式不正确。')
            if key != 'new_password':
                value = value.strip()
            if spec['max_length'] and len(value) > spec['max_length']:
                raise InputError('填写的内容超过长度限制。')
            if spec['required'] and not value:
                raise InputError('请完整填写必填信息后再提交。')
            if spec['choices'] and value not in {choice[0] for choice in spec['choices']}:
                raise InputError('请选择有效选项。')
        clean[key] = value
    if creating and any(item['required'] and item['key'] not in clean for item in fields.values()):
        raise InputError('请完整填写必填信息后再提交。')
    return clean


def revoke_sessions(username):
    store = import_module(settings.SESSION_ENGINE).SessionStore
    for session in Session.objects.filter(expire_date__gt=timezone.now()).iterator():
        if session.get_decoded().get('user') == username:
            store(session_key=session.session_key).delete()


@require_http_methods(['POST'])
def login(request):
    try:
        data = read_payload(request)
    except InputError as error:
        return reply(code=error.code, message=error.message, error='advanced_required' if error.message == '管理端仅限高级用户使用。' else None)
    user = authenticate_credentials(data.get('username'), data.get('password'))
    if not user:
        return reply(code=400, message='用户名或密码错误')
    if not user.is_advanced:
        return reply(code=403, message='管理端仅限高级用户使用。')
    start_session(request, user)
    log_action(user, 'session', user, 'login', [])
    return reply({'username': user.username, 'is_advanced': True, 'language': user.language})


@advanced_required
@require_http_methods(['GET'])
def overview(request):
    return reply({'counts': {'users': User.objects.count(), 'advanced': User.objects.filter(is_advanced=True).count(),
        'documents': Document.objects.count(), 'plugins': Plugin.objects.count(), 'installations': Installation.objects.count(),
        'pending_feedback': Feedback.objects.exclude(status='done').count()},
        'database': {'engine': connection.vendor, 'name': str(connection.settings_dict['NAME'])},
        'recent': [serialize('audit', item) for item in AuditLog.objects.select_related('actor')[:8]]})


@advanced_required
@require_http_methods(['GET', 'POST'])
def records(request, resource):
    if resource not in SPECS:
        return reply(code=404, message='数据类型不存在。')
    if request.method == 'GET':
        items = queryset(resource)
        query = request.GET.get('q', '').strip()[:120]
        if query:
            expression = Q()
            for key in SPECS[resource]['search']:
                expression |= Q(**{f'{key}__icontains': query})
            items = items.filter(expression)
        try:
            page = max(1, int(request.GET.get('page', 1)))
        except ValueError:
            page = 1
        total = items.count()
        return reply({'items': [serialize(resource, item) for item in items[(page - 1) * 20:page * 20]],
                      'page': page, 'page_size': 20, 'total': total, 'schema': metadata(resource)})
    if not SPECS[resource]['create']:
        return reply(code=405, message='此数据不支持新建。')
    return mutate(request, resource)


@advanced_required
@require_http_methods(['GET', 'PATCH', 'DELETE'])
def record(request, resource, object_id):
    if resource not in SPECS:
        return reply(code=404, message='数据类型不存在。')
    if request.method == 'GET':
        item = queryset(resource).filter(pk=object_id).first()
        return reply({'item': serialize(resource, item, True), 'schema': metadata(resource)}) if item else reply(code=404, message='记录不存在。')
    return mutate(request, resource, object_id)


def mutate(request, resource, object_id=None):
    spec = SPECS[resource]
    try:
        with transaction.atomic():
            operator = locked_operator(request, resource == 'users')
            item = spec['model'].objects.select_for_update().filter(pk=object_id).first() if object_id else spec['model']()
            if item is None:
                raise InputError('记录不存在。', 404)
            if request.method == 'DELETE':
                if not spec['delete'] or (resource == 'plugins' and item.is_builtin):
                    raise InputError('此记录不允许删除。', 403)
                log_action(operator, resource, item, 'delete', [])
                item.delete()
                return reply(message='记录已删除。')
            if not spec['fields']:
                raise InputError('操作日志仅供查看。', 405)
            data = validated_fields(resource, read_payload(request), object_id is None)
            password = data.pop('new_password', '')
            if resource == 'users':
                if object_id is None and not password:
                    raise InputError('新建用户必须设置密码。')
                if password and len(password) < 8:
                    raise InputError('密码至少需要八个字符。')
                if item.pk == operator.pk and data.get('is_advanced') is False:
                    raise InputError('不能撤销自己的高级用户权限。', 409)
                if 'username' in data and User.objects.filter(username=data['username']).exists():
                    raise InputError('用户名已存在', 409)
                if password:
                    item.password = make_password(password)
            if resource == 'plugins':
                if item.is_builtin and 'target' in data and data['target'] != item.target:
                    raise InputError('内置工具地址不能修改。')
                if item.is_builtin and item.target in ('/video', '/terminal') and data.get('requires_advanced') is False:
                    raise InputError('摄像头和终端必须保留高级用户权限。')
                if not item.is_builtin and 'target' in data:
                    parsed = urlsplit(data['target'])
                    URLValidator(schemes=['http', 'https'])(data['target'])
                    if parsed.username or parsed.password or any(ord(char) < 32 for char in data['target']):
                        raise InputError('网页工具地址不合法。')
            if resource == 'documents' and object_id is None:
                item.user, item.author = operator, operator.username
            for key, value in data.items():
                setattr(item, key, value)
            if resource == 'releases' and item.is_published and (not item.title_en.strip() or not item.content_en.strip()):
                raise InputError('发布前请补全中文与英文标题和变更内容。')
            item.full_clean()
            item.save()
            changed = list(data) + (['password_changed'] if password else [])
            log_action(operator, resource, item, 'create' if object_id is None else 'update', changed)
            if password and object_id:
                revoke_sessions(item.username)
                if operator.pk == item.pk:
                    request.session.flush()
            return reply({'id': item.pk}, message='记录已保存。')
    except InputError as error:
        return reply(code=error.code, message=error.message, error='advanced_required' if error.message == '管理端仅限高级用户使用。' else None)
    except (ValidationError, ValueError):
        return reply(code=400, message='填写的信息不符合要求，请检查后重新提交。')
    except IntegrityError:
        return reply(code=409, message='账号信息或记录已存在，请检查后重试。')
