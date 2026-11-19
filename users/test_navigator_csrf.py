from django.http import JsonResponse
from django.test import Client, SimpleTestCase
from unittest.mock import patch


class NavigatorCsrfTests(SimpleTestCase):
    origin = 'https://l1z00505038.zicp.fun'

    def setUp(self):
        authenticated = patch('users.middleware.current_user', return_value=object())
        authenticated.start()
        self.addCleanup(authenticated.stop)

    def client_with_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.get('/csrf/', HTTP_HOST='localhost:8084')
        return client

    def test_tunnel_origin_is_accepted_behind_http_proxy(self):
        client = self.client_with_csrf()
        with patch('users.services.navigator_service.insert_navigator_order', return_value=JsonResponse({'code': 200})) as insert:
            response = client.post('/users/insert_navigator_order/', {'id': 1, 'target_index': 0},
                content_type='application/json', HTTP_HOST='localhost:8084', HTTP_ORIGIN=self.origin,
                HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        self.assertEqual(response.status_code, 200)
        insert.assert_called_once()

    def test_same_origin_frontend_host_is_accepted_on_any_port(self):
        for host in ['localhost', 'localhost:5187', '192.168.1.130:38080']:
            with self.subTest(host=host):
                client = self.client_with_csrf()
                with patch('users.services.navigator_service.insert_navigator_order', return_value=JsonResponse({'code': 200})) as insert:
                    response = client.post('/users/insert_navigator_order/', {}, content_type='application/json',
                        HTTP_HOST=host, HTTP_ORIGIN=f'http://{host}',
                        HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
                self.assertEqual(response.status_code, 200)
                insert.assert_called_once()

    def test_rewritten_host_reproduces_localhost_failure(self):
        client = self.client_with_csrf()
        response = client.post('/users/insert_navigator_order/', {}, content_type='application/json',
            HTTP_HOST='localhost:8084', HTTP_ORIGIN='http://localhost',
            HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()['reason_code'], 'origin_mismatch')

    def test_untrusted_origin_is_rejected_even_with_valid_token(self):
        client = self.client_with_csrf()
        with patch('users.services.navigator_service.insert_navigator_order') as insert:
            response = client.post('/users/insert_navigator_order/', {}, content_type='application/json',
                HTTP_HOST='localhost:8084', HTTP_ORIGIN='https://untrusted.example',
                HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()['error'], 'csrf_failed')
        self.assertEqual(response.json()['reason_code'], 'origin_mismatch')
        insert.assert_not_called()

    def test_missing_csrf_token_still_rejected(self):
        response = Client(enforce_csrf_checks=True).post('/users/insert_navigator_order/', {},
            content_type='application/json', HTTP_ORIGIN=self.origin)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()['reason_code'], 'token_missing')

    def test_same_origin_with_invalid_token_is_rejected(self):
        client = self.client_with_csrf()
        response = client.post('/users/insert_navigator_order/', {}, content_type='application/json',
            HTTP_HOST='localhost', HTTP_ORIGIN='http://localhost', HTTP_X_CSRFTOKEN='invalid')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()['reason_code'], 'token_invalid')
