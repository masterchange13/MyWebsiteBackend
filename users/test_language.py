import json
from django.test import Client, TestCase
from users.models.user_model import User


class LanguagePreferenceTests(TestCase):
    def setUp(self):
        self.reader = User.objects.create(username='reader', password='test', email='reader@example.test')
        self.other = User.objects.create(username='other', password='test', email='other@example.test')

    def login_session(self, client):
        session = client.session
        session['user'] = self.reader.username
        session.save()

    def test_language_is_saved_in_database_and_loaded_in_another_session(self):
        self.login_session(self.client)
        response = self.client.post('/users/language/', json.dumps({'language': 'en', 'id': self.other.pk}), content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.reader.refresh_from_db()
        self.other.refresh_from_db()
        self.assertEqual(self.reader.language, 'en')
        self.assertEqual(self.other.language, 'zh-CN')
        second = Client()
        self.login_session(second)
        self.assertEqual(second.get('/users/language/').json()['data']['language'], 'en')
        self.assertEqual(second.get('/users/me/').json()['data']['language'], 'en')

    def test_invalid_language_or_payload_cannot_change_preference(self):
        self.login_session(self.client)
        for payload in ['invalid json', '[]', '{"language": "fr"}', '{"language": ["en"]}', '{}']:
            self.assertEqual(self.client.post('/users/language/', payload, content_type='application/json').status_code, 400)
        self.reader.refresh_from_db()
        self.assertEqual(self.reader.language, 'zh-CN')

    def test_guest_preference_is_session_scoped_and_never_changes_users(self):
        self.assertEqual(self.client.get('/users/language/').json()['data']['language'], 'zh-CN')
        response = self.client.post('/users/language/', {'language': 'en'}, content_type='application/json')
        self.assertFalse(response.json()['data']['saved_to_account'])
        self.assertEqual(self.client.get('/users/language/').json()['data']['language'], 'en')
        self.assertEqual(Client().get('/users/language/').json()['data']['language'], 'zh-CN')

    def test_language_writes_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.login_session(client)
        self.assertEqual(client.post('/users/language/', {'language': 'en'}, content_type='application/json').status_code, 403)
        client.get('/csrf/')
        response = client.post('/users/language/', {'language': 'en'}, content_type='application/json', HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        self.assertEqual(response.status_code, 200)
