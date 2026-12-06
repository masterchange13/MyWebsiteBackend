from functools import wraps
from django.http import JsonResponse
from users.access import current_user


def reply(data=None, code=200, message='success', error=None):
    payload = {'code': code, 'message': message, 'data': data or {}}
    if error:
        payload['error'] = error
    response = JsonResponse(payload, status=code)
    response['Cache-Control'] = 'private, no-store'
    return response


def advanced_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        user = current_user(request.session)
        if not user:
            return reply(code=401, message='请先登录后再操作。')
        if not user.is_advanced:
            return reply(code=403, message='管理端仅限高级用户使用。', error='advanced_required')
        request.operator = user
        return view(request, *args, **kwargs)
    return wrapped
