from django.test import TestCase
from users.models.user_model import User


class WebsiteLoginTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(username='reader', email='reader@example.test', password='unused')

    def test_anonymous_visitors_cannot_read_functional_apis_or_downloads(self):
        for url in ['/document/getAll/', '/document/detail/1/', '/document/comment/list/',
                    '/music/get_all', '/media/music/audio/song.mp3', '/media/music/covers/cover.png',
                    '/users/detail/1/', '/users/getAllNavigators/', '/feedback/list/',
                    '/plugins/', '/ebooks/', '/video/status/', '/terminal/status/', '/system-status/']:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json()['error'], 'login_required')
                self.assertIn('no-store', response['Cache-Control'])

    def test_signin_bootstrap_and_registration_availability_remain_public(self):
        for url in ['/csrf/', '/site-settings/', '/users/language/']:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        data = self.client.get('/users/check-username/', {'username': self.user.username}).json()['data']
        self.assertEqual(data, {'exists': True})

    def test_stale_or_deleted_account_sessions_do_not_grant_access(self):
        session = self.client.session
        session['user'] = 'deleted-account'
        session.save()
        self.assertEqual(self.client.get('/document/getAll/').status_code, 401)

    def test_authenticated_account_can_access_and_logout_revokes_access(self):
        session = self.client.session
        session['user'] = self.user.username
        session.save()
        self.assertEqual(self.client.get('/users/me/').status_code, 200)
        response = self.client.get('/document/getAll/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('no-store', response['Cache-Control'])
        self.client.session.flush()
        self.assertEqual(self.client.get('/document/getAll/').status_code, 401)

    def test_django_admin_still_uses_its_own_login(self):
        self.assertEqual(self.client.get('/admin/login/').status_code, 200)
