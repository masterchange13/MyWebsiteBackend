from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin
from users.access import current_user
from .models import Installation

API_TO_TOOL = {
    '/ebooks/': '/ebooks', '/agent/': '/agent', '/qimen/': '/qiMen', '/timetable/': '/timetable',
    '/decision/': '/decision', '/email/': '/email', '/video/': '/video',
    '/video_feed': '/video', '/terminal/session/': '/terminal',
}


def builtin_installed(user, target):
    return bool(user and Installation.objects.filter(user=user, plugin__is_builtin=True,
        plugin__target=target, plugin__is_published=True).exclude(
            plugin__requires_advanced=True, user__is_advanced=False).exists())


class InstalledPluginMiddleware(MiddlewareMixin):
    def process_view(self, request, view_func, view_args, view_kwargs):
        # Releasing a session must remain possible after uninstalling.
        if request.path == '/terminal/session/close/':
            return None
        target = next((target for prefix, target in API_TO_TOOL.items() if request.path.startswith(prefix)), None)
        if not target:
            return None
        user = current_user(request.session)
        if not user:
            return None  # Existing views keep their login responses.
        if target in ('/video', '/terminal') and not user.is_advanced:
            return None  # Keep the feature's explicit advanced-user explanation.
        if not builtin_installed(user, target):
            return JsonResponse({'code': 403, 'error': 'plugin_not_installed',
                'message': '请先在插件市场安装此工具，安装后才能使用。', 'data': {'builtin_route': target}}, status=403)
