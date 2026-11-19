import json
from unittest.mock import patch

from django.contrib.auth.hashers import check_password, make_password
from django.test import TestCase
from users.models.user_model import User


class AuthenticationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(username='auth-reader', email='auth@example.test', password=make_password('Test-password-123'))

    def post(self, url, data):
        return self.client.post(url, json.dumps(data), content_type='application/json')

    def test_valid_credentials_create_session_and_profile(self):
        with patch('users.services.user_service.presence_service'), patch('users.services.user_service._broadcast_online_status'), patch('users.services.user_service._broadcast_online_snapshot'):
            response = self.post('/users/login/', {'username': self.user.username, 'password': 'Test-password-123'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.session['user'], self.user.username)
        self.assertEqual(self.client.get('/users/me/').json()['data']['id'], self.user.pk)

    def test_wrong_and_missing_passwords_report_business_errors(self):
        response = self.post('/users/login/', {'username': self.user.username, 'password': 'wrong-password'})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['message'], '用户名或密码错误')
        response = self.post('/users/login/', {'username': self.user.username})
        self.assertEqual(response.json()['message'], '缺少用户名或密码')

    def test_register_new_user_and_report_duplicate_username(self):
        response = self.post('/users/register/', {'username': 'fresh-reader', 'password': 'Test-password-456', 'email': 'fresh@example.test'})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(check_password('Test-password-456', User.objects.get(username='fresh-reader').password))
        response = self.post('/users/register/', {'username': self.user.username, 'password': 'whatever-password', 'email': 'unused@example.test'})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['message'], '用户名已存在')

    def test_username_availability_requires_query_parameter(self):
        self.assertEqual(self.client.get('/users/detail/', {'username': self.user.username}).status_code, 401)
        available = self.client.get('/users/check-username/', {'username': self.user.username})
        self.assertEqual(available.json()['data'], {'exists': True})
        session = self.client.session
        session['user'] = self.user.username
        session.save()
        self.assertEqual(self.client.get('/users/detail/').status_code, 400)
        response = self.client.get('/users/detail/', {'username': self.user.username})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['data']['id'], self.user.pk)
        self.assertEqual(self.client.get('/users/detail/', {'username': 'not-registered'}).status_code, 404)
