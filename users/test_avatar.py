import io
from pathlib import Path
import tempfile

from PIL import Image, PngImagePlugin
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from users.models.user_model import User


class AvatarTests(TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.override = override_settings(AVATAR_ROOT=self.folder.name)
        self.override.enable()
        self.addCleanup(self.folder.cleanup)
        self.addCleanup(self.override.disable)
        self.user = User.objects.create(username='avatar-owner', email='avatar@example.test', password='unused')
        self.other = User.objects.create(username='other', email='other@example.test', password='unused')
        session = self.client.session
        session['user'] = self.user.username
        session.save()

    def image(self):
        output = io.BytesIO()
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text('private-test', 'must be removed')
        Image.new('RGB', (800, 400), '#2288aa').save(output, 'PNG', pnginfo=metadata)
        return SimpleUploadedFile('../../photo.jpg', output.getvalue(), content_type='image/jpeg')

    def test_avatar_is_local_resized_reencoded_and_exposed_by_profile(self):
        response = self.client.post('/users/avatar/', {'avatar': self.image(), 'user_id': self.other.pk})
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db(); self.other.refresh_from_db()
        self.assertTrue(self.user.avatar.endswith('.png'))
        self.assertEqual(self.other.avatar, '')
        path = Path(self.folder.name) / self.user.avatar
        self.assertTrue(path.is_file())
        with Image.open(path) as image:
            self.assertEqual(image.size, (512, 256))
            self.assertNotIn('private-test', image.info)
        url = response.json()['data']['avatar_url']
        self.assertEqual(self.client.get('/users/me/').json()['data']['avatar_url'], url)
        result = self.client.get(url.removeprefix('/api'))
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result['Content-Type'], 'image/png')

    def test_replacing_and_removing_avatars_clean_up_old_files(self):
        self.client.post('/users/avatar/', {'avatar': self.image()})
        self.user.refresh_from_db()
        old = Path(self.folder.name) / self.user.avatar
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post('/users/avatar/', {'avatar': self.image()})
        self.assertFalse(old.exists())
        self.user.refresh_from_db()
        latest = Path(self.folder.name) / self.user.avatar
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.delete('/users/avatar/').status_code, 200)
        self.assertFalse(latest.exists())
        self.user.refresh_from_db()
        self.assertEqual(self.user.avatar, '')

    def test_invalid_and_oversized_files_are_rejected(self):
        for data in [b'<svg onload="alert(1)"/>', b'not a photo', b'x' * (3 * 1024 * 1024 + 1)]:
            response = self.client.post('/users/avatar/', {'avatar': SimpleUploadedFile('fake.png', data)})
            self.assertEqual(response.status_code, 400)
        self.assertEqual(list(Path(self.folder.name).iterdir()), [])

    def test_jpeg_exif_metadata_is_removed(self):
        output = io.BytesIO()
        exif = Image.Exif()
        exif[315] = 'test-only-metadata'
        Image.new('RGB', (40, 40)).save(output, 'JPEG', exif=exif)
        response = self.client.post('/users/avatar/', {'avatar': SimpleUploadedFile('a.jpg', output.getvalue())})
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        with Image.open(Path(self.folder.name) / self.user.avatar) as result:
            self.assertEqual(dict(result.getexif()), {})

    def test_upload_needs_login_and_csrf(self):
        client = Client(enforce_csrf_checks=True)
        session = client.session; session['user'] = self.user.username; session.save()
        self.assertEqual(client.post('/users/avatar/', {'avatar': self.image()}).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.post('/users/avatar/', {'avatar': self.image()}).status_code, 401)
