from django.http import JsonResponse
from django.views.decorators.http import require_GET
from users.models.user_model import User


@require_GET
def check_username(request):
    username = request.GET.get('username', '').strip()
    if not username or len(username) > 255:
        return JsonResponse({'code': 400, 'message': '请填写有效的用户名。', 'data': {}}, status=400)
    return JsonResponse({'code': 200, 'data': {'exists': User.objects.filter(username=username).exists()}})
