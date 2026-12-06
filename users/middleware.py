from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin
from django.utils.cache import patch_cache_control
from users.access import current_user


class WebsiteLoginMiddleware(MiddlewareMixin):
    """Default-deny website APIs; Django admin keeps its own authentication."""
    PUBLIC = {
        '/csrf/': {'GET', 'HEAD'},
        '/site-settings/': {'GET', 'HEAD'},  # Appearance of the sign-in page.
        '/users/language/': {'GET', 'POST', 'HEAD'},
        '/users/login/': {'POST'},
        '/management/login/': {'POST'},
        '/users/register/': {'POST'},
        '/users/check-username/': {'GET', 'HEAD'},
    }

    def is_public(self, request):
        return request.path.startswith(('/admin/', '/static/')) or request.method in self.PUBLIC.get(request.path, set())

    def process_view(self, request, view_func, view_args, view_kwargs):
        if self.is_public(request):
            return None
        if not current_user(request.session):
            return JsonResponse({'code': 401, 'error': 'login_required', 'message': '请先登录后再操作。', 'data': {}}, status=401)

    def process_response(self, request, response):
        if not self.is_public(request):
            patch_cache_control(response, no_store=True)
        return response
