import json

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from users.models.user_model import User

LANGUAGES = {'zh-CN', 'en'}


@require_http_methods(['GET', 'POST'])
def language_preference(request):
    username = request.session.get('user')
    user = User.objects.filter(username=username).first() if username else None
    if request.method == 'POST':
        try:
            payload = json.loads(request.body or '{}')
        except (ValueError, UnicodeDecodeError):
            payload = None
        language = payload.get('language') if isinstance(payload, dict) else None
        if not isinstance(language, str) or language not in LANGUAGES:
            return JsonResponse({'code': 400, 'message': '请选择简体中文或英文。', 'data': {}}, status=400)
        if user:
            # The current session determines the owner; ignore any supplied user id.
            User.objects.filter(pk=user.pk).update(language=language)
        request.session['language'] = language
    else:
        language = user.language if user else request.session.get('language', 'zh-CN')
    return JsonResponse({'code': 200, 'message': 'success', 'data': {'language': language, 'saved_to_account': user is not None}})
