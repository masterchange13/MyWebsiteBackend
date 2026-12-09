from django.db.models import Q
from django.views.decorators.http import require_GET
from users.access import current_user
from website_admin.access import reply
from .models import Release


@require_GET
def releases(request):
    if not current_user(request.session):
        return reply(code=401, message='请先登录后再操作。')
    items = Release.objects.filter(is_published=True)
    kind = request.GET.get('kind', '')
    if kind:
        if kind not in dict(Release._meta.get_field('kind').choices):
            return reply(code=400, message='请选择有效的变更类型。')
        items = items.filter(kind=kind)
    query = request.GET.get('q', '').strip()[:200]
    if query:
        items = items.filter(Q(version__icontains=query) | Q(title__icontains=query) | Q(title_en__icontains=query) | Q(content__icontains=query) | Q(content_en__icontains=query))
    try:
        page = int(request.GET.get('page', 1))
        if not 1 <= page <= 1000000:
            raise ValueError()
    except (ValueError, TypeError):
        return reply(code=400, message='页码格式不正确。')
    total = items.count()
    data = list(items.values('id', 'version', 'title', 'title_en', 'content', 'content_en', 'kind', 'release_date', 'updated_at')[(page - 1) * 10:page * 10])
    return reply({'items': data, 'total': total, 'page': page, 'page_size': 10})
