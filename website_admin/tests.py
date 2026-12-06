import json
from unittest.mock import patch
from django.contrib.auth.hashers import make_password, check_password
from django.test import Client, TestCase
from config.models import Feedback, WebsiteSetting
from document.models.document_model import Document
from document.models.comment_model import Comment
from plugins.models import Plugin
from users.models.user_model import User
from .models import AuditLog


class WebsiteAdministrationTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create(username='manager', email='manager@example.test', password=make_password('Admin-test-123'), is_advanced=True)
        self.reader = User.objects.create(username='reader', email='reader@example.test', password=make_password('Reader-test-123'))
        self.login(self.admin)

    def login(self, user, client=None):
        session = (client or self.client).session
        session['user'] = user.username
        session.save()

    def send(self, method, path, data, client=None, **extra):
        return getattr(client or self.client, method)(path, json.dumps(data), content_type='application/json', **extra)

    def test_management_requires_a_current_advanced_account(self):
        self.assertEqual(Client().get('/management/overview/').status_code, 401)
        self.login(self.reader)
        for path in ['/management/overview/', '/management/records/users/', '/management/records/audit/']:
            self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(self.send('post', '/management/records/users/', {}).status_code, 403)
        self.login(self.admin)
        self.assertEqual(self.client.get('/management/overview/').status_code, 200)
        User.objects.filter(pk=self.admin.pk).update(is_advanced=False)
        self.assertEqual(self.client.get('/management/overview/').status_code, 403)

    def test_management_login_refuses_ordinary_users_and_invalid_credentials(self):
        guest = Client()
        self.assertEqual(self.send('post', '/management/login/', {'username': 'reader', 'password': 'Reader-test-123'}, guest).status_code, 403)
        self.assertNotIn('user', guest.session)

    def test_stored_password_hash_is_not_accepted_as_a_plaintext_password(self):
        guest = Client()
        response = self.send('post', '/management/login/', {'username': 'manager', 'password': self.admin.password}, guest)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.send('post', '/management/login/', {'username': 'manager', 'password': 'wrong'}, guest).status_code, 400)
        self.assertNotIn('user', guest.session)

    def test_management_login_and_mutations_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        credentials = {'username': 'manager', 'password': 'Admin-test-123'}
        self.assertEqual(self.send('post', '/management/login/', credentials, client).status_code, 403)
        client.get('/csrf/')
        with patch('users.services.user_service.presence_service'), patch('users.services.user_service._broadcast_online_status'), patch('users.services.user_service._broadcast_online_snapshot'):
            response = self.send('post', '/management/login/', credentials, client, HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(client.session['user'], 'manager')
        self.assertEqual(self.send('post', '/management/records/users/', {}, client).status_code, 403)

    def test_user_list_never_exposes_passwords_and_has_pagination(self):
        response = self.client.get('/management/records/users/').json()['data']
        self.assertEqual(response['total'], 2)
        self.assertEqual(response['page_size'], 20)
        self.assertNotIn('password', response['items'][0])
        detail = self.client.get(f'/management/records/users/{self.reader.pk}/').json()['data']['item']
        self.assertNotIn('password', detail)
        self.assertNotIn('new_password', detail)

    def test_create_user_hashes_password_and_records_field_names_only(self):
        response = self.send('post', '/management/records/users/', {'username': 'new-reader', 'email': 'new@example.test', 'language': 'en', 'new_password': 'New-test-456', 'is_advanced': False})
        self.assertEqual(response.status_code, 200, response.content)
        user = User.objects.get(username='new-reader')
        self.assertTrue(check_password('New-test-456', user.password))
        log = AuditLog.objects.get(resource='users')
        self.assertIn('password_changed', log.fields)
        self.assertNotIn('New-test-456', json.dumps(log.fields))

    def test_password_reset_revokes_existing_target_sessions(self):
        reader_client = Client()
        self.login(self.reader, reader_client)
        self.assertEqual(reader_client.get('/users/me/').status_code, 200)
        response = self.send('patch', f'/management/records/users/{self.reader.pk}/', {'new_password': 'Changed-test-789'})
        self.assertEqual(response.status_code, 200)
        self.reader.refresh_from_db()
        self.assertTrue(check_password('Changed-test-789', self.reader.password))
        self.assertEqual(reader_client.get('/users/me/').status_code, 401)

    def test_self_demotion_and_mass_assignment_are_rejected(self):
        self.assertEqual(self.send('patch', f'/management/records/users/{self.admin.pk}/', {'is_advanced': False}).status_code, 409)
        self.assertEqual(self.send('patch', f'/management/records/users/{self.reader.pk}/', {'password': 'raw'}).status_code, 400)
        self.assertEqual(self.send('patch', f'/management/records/users/{self.reader.pk}/', {'username': 'renamed'}).status_code, 400)
        self.assertEqual(self.client.get('/management/records/django_session/').status_code, 404)
        self.assertEqual(self.client.delete(f'/management/records/users/{self.reader.pk}/').status_code, 403)

    def test_role_changes_are_persisted_and_permission_is_rechecked(self):
        response = self.send('patch', f'/management/records/users/{self.reader.pk}/', {'is_advanced': True})
        self.assertEqual(response.status_code, 200)
        self.reader.refresh_from_db()
        self.assertTrue(self.reader.is_advanced)
        second = Client(); self.login(self.reader, second)
        self.assertEqual(second.get('/management/overview/').status_code, 200)
        self.send('patch', f'/management/records/users/{self.reader.pk}/', {'is_advanced': False})
        self.assertEqual(second.get('/management/overview/').status_code, 403)

    def test_builtin_addresses_and_terminal_restrictions_cannot_be_changed(self):
        plugin = Plugin.objects.get(is_builtin=True, target='/terminal')
        self.assertEqual(self.send('patch', f'/management/records/plugins/{plugin.pk}/', {'target': '/calculator'}).status_code, 400)
        self.assertEqual(self.send('patch', f'/management/records/plugins/{plugin.pk}/', {'requires_advanced': False}).status_code, 400)
        self.assertEqual(self.client.delete(f'/management/records/plugins/{plugin.pk}/').status_code, 403)
        self.assertEqual(self.send('patch', f'/management/records/plugins/{plugin.pk}/', {'is_published': False}).status_code, 200)

    def test_community_plugin_urls_are_validated(self):
        plugin = Plugin.objects.create(name='Tool', description='A tool', target='https://example.test', author=self.reader)
        self.assertEqual(self.send('patch', f'/management/records/plugins/{plugin.pk}/', {'target': 'javascript:alert(1)'}).status_code, 400)

    def test_documents_can_be_created_edited_and_deleted_with_comments(self):
        response = self.send('post', '/management/records/documents/', {'title': '管理文章', 'content': '<p>Test</p>', 'is_public': False})
        self.assertEqual(response.status_code, 200, response.content)
        document = Document.objects.get(pk=response.json()['data']['id'])
        self.assertEqual(document.user, self.admin)
        Comment.objects.create(document=document, author='reader', content='hello')
        self.assertEqual(self.send('patch', f'/management/records/documents/{document.pk}/', {'title': '新标题'}).status_code, 200)
        self.assertEqual(self.client.delete(f'/management/records/documents/{document.pk}/').status_code, 200)
        self.assertFalse(Comment.objects.filter(document_id=document.pk).exists())
        self.assertEqual(AuditLog.objects.filter(resource='documents').count(), 3)

    def test_feedback_reply_is_persisted_without_overwriting_original_feedback(self):
        feedback = Feedback.objects.create(user=self.reader, title='建议', content='原始内容')
        response = self.send('patch', f'/management/records/feedback/{feedback.pk}/', {'status': 'done', 'reply': '已处理'})
        self.assertEqual(response.status_code, 200)
        feedback.refresh_from_db()
        self.assertEqual(feedback.reply, '已处理')
        self.assertEqual(feedback.content, '原始内容')

    def test_global_configuration_is_restricted_and_audited(self):
        self.login(self.reader)
        self.assertEqual(self.send('post', '/site-settings/save/', {'site_title': 'forbidden'}).status_code, 403)
        self.login(self.admin)
        self.assertEqual(self.send('post', '/site-settings/save/', {'site_title': 'Managed website'}).status_code, 200)
        self.assertEqual(WebsiteSetting.objects.get(key='default').site_title, 'Managed website')
        self.assertTrue(AuditLog.objects.filter(resource='settings', actor=self.admin).exists())

    def test_audit_records_are_readonly_and_search_is_filtered(self):
        AuditLog.objects.create(actor=self.admin, actor_name='manager', resource='users', action='update', object_label='special')
        response = self.client.get('/management/records/audit/', {'q': 'special'}).json()['data']
        self.assertEqual(response['total'], 1)
        item = AuditLog.objects.first()
        self.assertEqual(self.send('patch', f'/management/records/audit/{item.pk}/', {}).status_code, 405)
        self.assertEqual(self.client.delete(f'/management/records/audit/{item.pk}/').status_code, 403)
        self.assertEqual(self.send('post', '/management/records/audit/', {}).status_code, 405)
