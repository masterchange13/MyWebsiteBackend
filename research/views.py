import json
from datetime import date
from functools import wraps
from urllib.parse import urlsplit
from django.db import transaction
from django.utils import timezone
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from users.access import current_user
from .models import ResearchEntry, ResearchProgress

LESSONS = {'question', 'literature', 'reading', 'design', 'reproducibility', 'writing'}
FIELDS = {
    'paper': {'authors', 'year', 'source', 'url', 'question', 'method', 'findings', 'limitations', 'next_steps'},
    'plan': {'objective', 'deliverable', 'steps', 'risks', 'review'},
    'experiment': {'hypothesis', 'environment', 'procedure', 'metrics', 'results', 'conclusion'},
}


def reply(data=None, code=200, message='success'):
    response = JsonResponse({'code': code, 'message': message, 'data': data or {}}, status=code)
    response['Cache-Control'] = 'private, no-store'
    return response


def authenticated(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        request.research_user = current_user(request.session)
        if not request.research_user:
            return reply(code=401, message='请先登录后再操作。')
        try:
            return view(request, *args, **kwargs)
        except (ValueError, TypeError, UnicodeError):
            return reply(code=400, message='科研记录格式不正确，请检查填写内容。')
    return wrapped


def payload(request):
    if len(request.body) > 250000:
        raise ValueError()
    value = json.loads(request.body or '{}')
    if not isinstance(value, dict):
        raise ValueError()
    return value


def serialize(entry):
    return {'id': entry.pk, 'kind': entry.kind, 'title': entry.title, 'status': entry.status,
            'fields': entry.fields, 'due_date': entry.due_date, 'version': entry.version, 'updated_at': entry.updated_at}


def clean(data, kind):
    if set(data) - {'kind', 'title', 'status', 'fields', 'due_date', 'version'} or kind not in FIELDS:
        raise ValueError()
    title, status, fields = data.get('title'), data.get('status', 'todo'), data.get('fields', {})
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200 or status not in ('todo', 'doing', 'done'):
        raise ValueError()
    if not isinstance(fields, dict) or set(fields) - FIELDS[kind]:
        raise ValueError()
    if any(not isinstance(value, str) or len(value) > 20000 for value in fields.values()):
        raise ValueError()
    url = fields.get('url', '').strip()
    if url:
        parsed = urlsplit(url)
        if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password or any(ord(c) < 32 for c in url):
            raise ValueError()
    due = data.get('due_date')
    if due is not None and not isinstance(due, str):
        raise ValueError()
    due = date.fromisoformat(due) if due else None
    return {'title': title.strip(), 'status': status, 'fields': fields, 'due_date': due}


@authenticated
@require_http_methods(['GET', 'POST'])
def entries(request):
    items = ResearchEntry.objects.filter(user=request.research_user)
    if request.method == 'POST':
        data = payload(request)
        kind = data.get('kind')
        entry = ResearchEntry.objects.create(user=request.research_user, kind=kind, **clean(data, kind))
        return reply(serialize(entry), code=201)
    kind, status, query = request.GET.get('kind'), request.GET.get('status'), request.GET.get('q', '').strip()[:200]
    if kind:
        if kind not in FIELDS: raise ValueError()
        items = items.filter(kind=kind)
    if status:
        if status not in ('todo', 'doing', 'done'): raise ValueError()
        items = items.filter(status=status)
    if query:
        items = items.filter(title__icontains=query)
    page = max(1, int(request.GET.get('page', 1)))
    total = items.count()
    return reply({'items': [serialize(entry) for entry in items[(page - 1) * 20:page * 20]], 'total': total, 'page': page})


@authenticated
@require_http_methods(['GET', 'PATCH', 'DELETE'])
def entry(request, entry_id):
    with transaction.atomic():
        item = ResearchEntry.objects.select_for_update().filter(pk=entry_id, user=request.research_user).first()
        if not item:
            return reply(code=404, message='科研记录不存在。')
        if request.method == 'GET':
            return reply(serialize(item))
        data = payload(request)
        if type(data.get('version')) is not int or data['version'] != item.version:
            return reply(code=409, message='记录已在其他页面更新，请刷新列表后重新编辑。')
        if request.method == 'DELETE':
            item.delete()
            return reply()
        if 'kind' in data and data['kind'] != item.kind:
            raise ValueError()
        for key, value in clean(data, item.kind).items():
            setattr(item, key, value)
        item.version += 1
        item.save()
        return reply(serialize(item))


@authenticated
@require_http_methods(['GET'])
def overview(request):
    items = ResearchEntry.objects.filter(user=request.research_user)
    counts = {kind: items.filter(kind=kind).count() for kind in FIELDS}
    counts['done'] = items.filter(status='done').count()
    counts['overdue'] = items.filter(kind='plan', due_date__lt=timezone.localdate()).exclude(status='done').count()
    return reply({'counts': counts, 'completed': list(ResearchProgress.objects.filter(user=request.research_user).values_list('lesson', flat=True))})


@authenticated
@require_http_methods(['POST', 'DELETE'])
def progress(request, lesson):
    if lesson not in LESSONS:
        return reply(code=404, message='课程不存在。')
    if request.method == 'POST':
        ResearchProgress.objects.get_or_create(user=request.research_user, lesson=lesson)
    else:
        ResearchProgress.objects.filter(user=request.research_user, lesson=lesson).delete()
    return reply({'completed': list(ResearchProgress.objects.filter(user=request.research_user).values_list('lesson', flat=True))})
