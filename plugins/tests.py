import json
from django.test import Client, TestCase
from users.models.user_model import User
from .models import Installation, Plugin


class PluginMarketTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(username='publisher', email='publisher@example.test', password='unused')
        self.other = User.objects.create(username='reader', email='reader@example.test', password='unused')
        self.login(self.user)

    def login(self, user):
        session = self.client.session
        session['user'] = user.username
        session.save()

    def publish(self, **overrides):
        data = dict(name='测试工具', description='一个网页计时器', category='productivity', target='https://example.com/timer', is_published=True)
        data.update(overrides)
        return self.client.post('/plugins/', json.dumps(data), content_type='application/json')

    def test_market_contains_real_builtin_routes(self):
        items = self.client.get('/plugins/').json()['data']['items']
        targets = {p['builtin_route'] for p in items if p['can_install']}
        self.assertTrue({'/timer', '/qiMen', '/calligraphy', '/sealCarving'}.issubset(targets))
        self.assertNotIn('/terminal', targets)
        self.assertTrue(all(not p['can_use'] and not p['installed'] and not p['target'] for p in items))

    def test_installation_controls_direct_api_access_and_uninstall_revokes_it(self):
        plugin = Plugin.objects.get(is_builtin=True, target='/ebooks')
        self.assertEqual(self.client.get('/ebooks/').json()['error'], 'plugin_not_installed')
        self.client.post(f'/plugins/{plugin.pk}/install/')
        item = next(item for item in self.client.get('/plugins/access/').json()['data']['items'] if item['id'] == plugin.pk)
        self.assertTrue(item['can_use'])
        self.assertTrue(item['installed'])
        self.assertEqual(self.client.get('/ebooks/').status_code, 200)
        self.login(self.other)
        self.assertEqual(self.client.get('/ebooks/').status_code, 403)
        self.login(self.user)
        self.client.delete(f'/plugins/{plugin.pk}/install/')
        self.assertEqual(self.client.get('/ebooks/').status_code, 403)

    def test_advanced_status_alone_does_not_grant_installation(self):
        User.objects.filter(pk=self.user.pk).update(is_advanced=True)
        self.assertEqual(self.client.post('/terminal/session/').json()['error'], 'plugin_not_installed')

    def test_builtins_can_be_searched_in_english_and_chinese(self):
        for query in ['Timer', '计时器']:
            items = self.client.get('/plugins/', {'q': query}).json()['data']['items']
            self.assertIn('/timer', [item['builtin_route'] for item in items])

    def test_uninstalling_terminal_requests_existing_console_shutdown(self):
        from django.core.cache import cache
        User.objects.filter(pk=self.user.pk).update(is_advanced=True)
        plugin = Plugin.objects.get(is_builtin=True, target='/terminal')
        self.client.post(f'/plugins/{plugin.pk}/install/')
        cache.set(f'terminal-session:{self.user.pk}', 'active-console')
        self.client.delete(f'/plugins/{plugin.pk}/install/')
        self.assertTrue(cache.get('terminal-stop:active-console'))
        self.assertEqual(cache.get(f'terminal-session:{self.user.pk}'), 'active-console')
        self.assertEqual(self.client.post('/terminal/session/').status_code, 403)
        cache.clear()

    def test_install_is_idempotent_and_account_scoped(self):
        plugin = Plugin.objects.get(is_builtin=True, target='/timer')
        for _ in range(2):
            self.assertEqual(self.client.post(f'/plugins/{plugin.pk}/install/').status_code, 200)
        self.assertEqual(Installation.objects.filter(user=self.user, plugin=plugin).count(), 1)
        self.login(self.other)
        self.assertEqual(self.client.get('/plugins/?mode=installed').json()['data']['items'], [])
        self.client.delete(f'/plugins/{plugin.pk}/install/')
        self.assertTrue(Installation.objects.filter(user=self.user, plugin=plugin).exists())
        self.login(self.user)
        self.client.delete(f'/plugins/{plugin.pk}/install/')
        self.assertFalse(Installation.objects.filter(user=self.user, plugin=plugin).exists())

    def test_publishing_editing_and_withdrawing_require_ownership(self):
        response = self.publish(author_id=self.other.pk, is_builtin=True, requires_advanced=True)
        self.assertEqual(response.status_code, 201)
        plugin = Plugin.objects.get(pk=response.json()['data']['id'])
        self.assertEqual(plugin.author, self.user)
        self.assertFalse(plugin.is_builtin)
        self.assertFalse(plugin.requires_advanced)
        self.login(self.other)
        self.assertEqual(self.client.delete(f'/plugins/{plugin.pk}/').status_code, 403)
        self.client.post(f'/plugins/{plugin.pk}/install/')
        self.login(self.user)
        self.assertEqual(self.client.delete(f'/plugins/{plugin.pk}/').status_code, 200)
        self.assertNotIn(plugin.pk, [p['id'] for p in self.client.get('/plugins/').json()['data']['items']])
        mine = self.client.get('/plugins/?mode=mine').json()['data']['items'][0]
        self.assertEqual(mine['target'], plugin.target)  # Draft editor retains its URL.
        self.login(self.other)
        installed = self.client.get('/plugins/?mode=installed').json()['data']['items'][0]
        self.assertFalse(installed['can_use'])
        self.assertEqual(installed['target'], '')
        self.assertEqual(self.client.post(f'/plugins/{plugin.pk}/install/').status_code, 404)

    def test_invalid_urls_and_route_injection_are_rejected(self):
        for url in ['javascript:alert(1)', '/terminal', '//example.com', 'data:text/html,bad', 'https://user:secret@example.com']:
            self.assertEqual(self.publish(target=url).status_code, 400, url)

    def test_advanced_plugin_permission_cannot_be_bypassed(self):
        plugin = Plugin.objects.get(is_builtin=True, target='/terminal')
        self.assertEqual(self.client.post(f'/plugins/{plugin.pk}/install/').status_code, 403)
        User.objects.filter(pk=self.user.pk).update(is_advanced=True)
        self.assertEqual(self.client.post(f'/plugins/{plugin.pk}/install/').status_code, 200)

    def test_csrf_and_login_are_required_for_publishing(self):
        client = Client(enforce_csrf_checks=True)
        session = client.session
        session['user'] = self.user.username
        session.save()
        self.assertEqual(client.post('/plugins/', '{}', content_type='application/json').status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get('/plugins/').status_code, 401)

    def test_owner_can_edit_and_search_plugin(self):
        plugin_id = self.publish(is_published=False).json()['data']['id']
        response = self.client.patch(f'/plugins/{plugin_id}/', json.dumps(dict(name='改名工具', description='练习', category='learning', target='https://example.com/updated', is_published=True)), content_type='application/json')
        self.assertEqual(response.status_code, 200)
        results = self.client.get('/plugins/', {'q': '改名', 'category': 'learning'}).json()['data']
        self.assertEqual(results['total'], 1)
        self.assertEqual(results['items'][0]['id'], plugin_id)
