from unittest.mock import patch
from asgiref.sync import sync_to_async
from channels.routing import URLRouter
from channels.sessions import SessionMiddlewareStack
from channels.testing import WebsocketCommunicator
from django.conf import settings
from django.test import TransactionTestCase
from users.models.user_model import User
from chat.routing import websocket_urlpatterns


class ChatLoginTests(TransactionTestCase):
    def setUp(self):
        self.user = User.objects.create(username='chat-reader', email='chat@example.test', password='unused')
        session = self.client.session
        session['user'] = self.user.username
        session.save()
        self.cookie = f'{settings.SESSION_COOKIE_NAME}={session.session_key}'.encode()

    def connection(self, username='chat-reader', authenticated=False):
        return WebsocketCommunicator(SessionMiddlewareStack(URLRouter(websocket_urlpatterns)),
            f'/chat/ws?username={username}', headers=[(b'cookie', self.cookie)] if authenticated else [])

    async def test_username_without_session_cannot_connect(self):
        connection = self.connection()
        self.assertFalse((await connection.connect())[0])
        await connection.disconnect()

    async def test_logged_in_user_cannot_impersonate_another_username(self):
        connection = self.connection('someone-else', True)
        self.assertFalse((await connection.connect())[0])
        await connection.disconnect()

    async def test_valid_session_connects_and_deleted_account_is_disconnected(self):
        with patch('chat.consumers.presence_service') as presence:
            presence.get_online_usernames.return_value = {'chat-reader'}
            connection = self.connection(authenticated=True)
            self.assertTrue((await connection.connect())[0])
            await connection.receive_json_from()
            await connection.receive_json_from()
            await sync_to_async(lambda: User.objects.filter(pk=self.user.pk).delete())()
            await connection.send_json_to({'data': 'must not be delivered', 'to': 'chat-reader'})
            event = await connection.receive_output()
            self.assertEqual(event['type'], 'websocket.close')
            self.assertEqual(event['code'], 4401)
            await connection.disconnect()
