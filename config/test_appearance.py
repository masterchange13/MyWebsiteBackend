from django.test import Client, TestCase
from users.models.user_model import User
from config.models import UserAppearance, WebsiteSetting, UserTheme


class AppearanceTests(TestCase):
    def setUp(self):
        self.reader = User.objects.create(username='style-reader', email='style@example.test', password='unused')
        self.other = User.objects.create(username='style-other', email='other-style@example.test', password='unused')
        self.login(self.client, self.reader)

    def login(self, client, user):
        session = client.session; session['user'] = user.username; session.save()

    def settings(self, **updates):
        data = dict(theme='ice', density='spacious', surface_style='solid', corner_style='rounded', font_scale='large', show_petals=False, accent_color='#00AAFF', background_color='#ffffff', text_color='')
        data.update(updates)
        return data

    def save(self, settings=None, version=0, client=None, **extra):
        return (client or self.client).post('/users/appearance/', {'settings': settings or self.settings(), 'version': version, **extra}, content_type='application/json')

    def test_requires_login_but_ordinary_users_can_save_and_read_across_sessions(self):
        self.assertEqual(Client().get('/users/appearance/').status_code, 401)
        self.assertEqual(self.client.get('/users/appearance/').json()['data'], {'settings': {}, 'version': 0, 'themes': []})
        response = self.save()
        self.assertEqual(response.status_code, 200)
        item = UserAppearance.objects.get(user=self.reader)
        self.assertEqual(item.settings['accent_color'], '#00aaff'); self.assertEqual(item.version, 1)
        second = Client(); self.login(second, self.reader)
        self.assertEqual(second.get('/users/appearance/').json()['data'], response.json()['data'])
        self.assertIn('no-store', second.get('/users/appearance/')['Cache-Control'])

    def test_account_isolation_and_global_settings_are_unchanged(self):
        global_settings = WebsiteSetting.objects.create(key='default', theme='forest')
        self.assertEqual(self.save(user_id=self.other.pk).status_code, 400)
        self.assertEqual(self.save().status_code, 200)
        self.assertFalse(UserAppearance.objects.filter(user=self.other).exists())
        self.login(self.client, self.other)
        self.assertEqual(self.client.get('/users/appearance/').json()['data']['settings'], {})
        self.assertEqual(self.save(self.settings(theme='berry')).status_code, 200)
        global_settings.refresh_from_db(); self.assertEqual(global_settings.theme, 'forest')
        self.assertEqual(UserAppearance.objects.get(user=self.reader).settings['theme'], 'ice')

    def test_validation_rejects_arbitrary_css_invalid_types_and_options(self):
        for changes in [{'theme': '__proto__'}, {'density': 'bad'}, {'surface_style': []}, {'corner_style': 'bad'}, {'font_scale': 20}, {'show_petals': 'false'}, {'accent_color': 'red;display:none'}, {'text_color': '#123'}, {'background_color': 'url(https://example.test)'}, {'css': 'body{}'}]:
            self.assertEqual(self.save(self.settings(**changes)).status_code, 400, changes)
        for body in ['[]', 'invalid json', '{"version": 0, "settings": {}}']:
            self.assertEqual(self.client.post('/users/appearance/', body, content_type='application/json').status_code, 400)
        self.assertFalse(UserAppearance.objects.exists())

    def test_conflicts_protect_against_stale_saves_and_resets(self):
        self.assertEqual(self.save().status_code, 200)
        self.assertEqual(self.save(self.settings(theme='forest'), version=0).status_code, 409)
        self.assertEqual(self.client.delete('/users/appearance/', {'version': 0}, content_type='application/json').status_code, 409)
        self.assertEqual(self.save(self.settings(theme='forest'), version=1).status_code, 200)
        self.assertEqual(self.client.delete('/users/appearance/', {'version': 2}, content_type='application/json').status_code, 200)
        reset = self.client.get('/users/appearance/').json()['data']
        self.assertEqual(reset['settings'], {}); self.assertEqual(reset['version'], 3)
        self.assertEqual(len(reset['themes']), 2)
        self.assertEqual(self.save(version=0).status_code, 409)
        self.assertEqual(self.save(version=3).status_code, 200)

    def test_reset_new_account_does_not_change_other_accounts(self):
        self.save()
        self.login(self.client, self.other)
        self.assertEqual(self.client.delete('/users/appearance/', {'version': 0}, content_type='application/json').status_code, 200)
        self.assertEqual(UserAppearance.objects.get(user=self.reader).version, 1)

    def test_saves_and_resets_require_csrf(self):
        client = Client(enforce_csrf_checks=True); self.login(client, self.reader)
        self.assertEqual(self.save(client=client).status_code, 403)
        client.get('/csrf/')
        response = client.post('/users/appearance/', {'settings': self.settings(), 'version': 0}, content_type='application/json', HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(client.delete('/users/appearance/', {'version': 1}, content_type='application/json').status_code, 403)

    def test_version_must_be_an_integer(self):
        for version in [True, '0', -1, None]:
            self.assertEqual(self.save(version=version).status_code, 400)

    def test_custom_palettes_are_named_archived_and_reusable_without_duplicates(self):
        first = self.save(theme_name='Ocean').json()['data']
        theme = first['themes'][0]
        self.assertEqual(theme['name'], 'Ocean'); self.assertEqual(theme['palette']['accent_color'], '#00aaff')
        self.assertNotIn('density', theme['palette'])
        self.assertEqual(self.save(self.settings(accent_color='#884422'), version=1, theme_name='Earth').status_code, 200)
        self.assertEqual(self.save(self.settings(density='compact'), version=2).status_code, 200)
        self.assertEqual(UserTheme.objects.filter(user=self.reader).count(), 2)
        self.assertEqual(UserTheme.objects.get(pk=theme['id']).palette, theme['palette'])
        second = Client(); self.login(second, self.reader)
        self.assertEqual(len(second.get('/users/appearance/').json()['data']['themes']), 2)
        self.login(self.client, self.other)
        self.assertEqual(self.client.get('/users/appearance/').json()['data']['themes'], [])

    def test_duplicate_names_and_bad_names_do_not_save_partial_preferences(self):
        self.assertEqual(self.save(theme_name='Ocean').status_code, 200)
        self.assertEqual(self.save(self.settings(accent_color='#884422'), version=1, theme_name='Ocean').status_code, 409)
        self.assertEqual(UserAppearance.objects.get(user=self.reader).version, 1)
        self.assertEqual(UserTheme.objects.count(), 1)
        for name in ['x' * 61, [], 'bad\nname']:
            self.assertEqual(self.save(version=1, theme_name=name).status_code, 400)

    def test_delete_theme_is_account_scoped_versioned_and_keeps_current_colors(self):
        data = self.save().json()['data']; pk = data['themes'][0]['id']
        url = f'/users/appearance/themes/{pk}/'
        self.login(self.client, self.other)
        self.assertEqual(self.client.delete(url, {'version': 0}, content_type='application/json').status_code, 404)
        self.login(self.client, self.reader)
        self.assertEqual(self.client.delete(url, {'version': 0}, content_type='application/json').status_code, 409)
        response = self.client.delete(url, {'version': 1}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['data']['settings'], data['settings'])
        self.assertEqual(response.json()['data']['themes'], []); self.assertEqual(response.json()['data']['version'], 2)
        self.assertEqual(self.client.delete(url, {'version': 2}, content_type='application/json').status_code, 404)

    def test_themes_are_retained_when_following_defaults_and_delete_requires_csrf(self):
        data = self.save().json()['data']; pk = data['themes'][0]['id']
        response = self.client.delete('/users/appearance/', {'version': 1}, content_type='application/json')
        self.assertEqual(len(response.json()['data']['themes']), 1)
        client = Client(enforce_csrf_checks=True); self.login(client, self.reader)
        self.assertEqual(client.delete(f'/users/appearance/themes/{pk}/', {'version': 2}, content_type='application/json').status_code, 403)

    def test_migration_preserves_existing_custom_colors_idempotently(self):
        from importlib import import_module
        from types import SimpleNamespace
        from django.apps import apps
        from django.db import connection
        UserAppearance.objects.create(user=self.reader, settings=self.settings(), version=7)
        migrate = import_module('config.migrations.0005_usertheme').preserve_existing_colors
        editor = SimpleNamespace(connection=connection)
        migrate(apps, editor); migrate(apps, editor)
        self.assertEqual(UserTheme.objects.filter(user=self.reader).count(), 1)
        self.assertEqual(UserAppearance.objects.get(user=self.reader).version, 7)
        self.assertEqual(self.save(version=7).status_code, 200)
        self.assertEqual(UserTheme.objects.filter(user=self.reader).count(), 1)
