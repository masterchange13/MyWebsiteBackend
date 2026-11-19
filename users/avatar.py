import io
import logging
import re
import uuid
import warnings
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError
from django.conf import settings
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_http_methods
from users.access import current_user
from users.models.user_model import User

logger = logging.getLogger(__name__)


def avatar_url(user):
    return f'/api/users/avatar/{user.pk}/?v={user.avatar[:-4]}' if user.avatar else ''


def avatar_root():
    return Path(settings.AVATAR_ROOT)


def delete_file(name):
    if re.fullmatch(r'[0-9a-f]{32}\.png', name or ''):
        try:
            (avatar_root() / name).unlink(missing_ok=True)
        except OSError:
            logger.warning('Unable to clean up an old avatar file', exc_info=True)


@require_http_methods(['POST', 'DELETE'])
def update_avatar(request):
    user = current_user(request.session)
    if not user:
        return JsonResponse({'code': 401, 'message': '请先登录。'}, status=401)
    name = ''
    if request.method == 'POST':
        upload = request.FILES.get('avatar')
        if not upload or upload.size > 3 * 1024 * 1024:
            return JsonResponse({'code': 400, 'message': '请选择不超过 3 MB 的 JPG、PNG 或 WebP 图片。'}, status=400)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('error', Image.DecompressionBombWarning)
                with Image.open(upload) as image:
                    if image.format not in ('JPEG', 'PNG', 'WEBP') or image.width * image.height > 12000000:
                        raise ValueError()
                    if getattr(image, 'is_animated', False):
                        raise ValueError()
                    image.load()
                    image = ImageOps.exif_transpose(image).convert('RGBA')
                    image.thumbnail((512, 512))
                    image.info.clear()
                    buffer = io.BytesIO()
                    image.save(buffer, format='PNG')
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
            return JsonResponse({'code': 400, 'message': '图片无法读取，请使用有效的静态 JPG、PNG 或 WebP 图片，像素总数不超过 1200 万。'}, status=400)
        name = uuid.uuid4().hex + '.png'
        try:
            avatar_root().mkdir(parents=True, exist_ok=True)
            with (avatar_root() / name).open('xb') as target:
                target.write(buffer.getvalue())
        except OSError:
            logger.exception('Unable to save avatar to local storage')
            delete_file(name)
            return JsonResponse({'code': 503, 'message': '头像目录不可写或磁盘空间不足，请检查服务器存储。'}, status=503)
    try:
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=user.pk)
            old = user.avatar
            user.avatar = name
            user.save(update_fields=['avatar'])
            if old:
                transaction.on_commit(lambda: delete_file(old))
    except Exception:
        delete_file(name)
        raise
    return JsonResponse({'code': 200, 'message': '头像已更新', 'data': {'avatar_url': avatar_url(user)}})


@require_http_methods(['GET', 'HEAD'])
def get_avatar(request, user_id):
    if not current_user(request.session):
        return JsonResponse({'code': 401, 'message': '请先登录。'}, status=401)
    user = User.objects.filter(pk=user_id).first()
    if not user or not re.fullmatch(r'[0-9a-f]{32}\.png', user.avatar):
        return HttpResponse(status=404)
    try:
        data = (avatar_root() / user.avatar).read_bytes()
    except FileNotFoundError:
        return HttpResponse(status=404)
    response = HttpResponse(data if request.method == 'GET' else b'', content_type='image/png')
    response['Content-Length'] = len(data)
    response['Cache-Control'] = 'private, max-age=300'
    response['X-Content-Type-Options'] = 'nosniff'
    return response
