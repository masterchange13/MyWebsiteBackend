from datetime import date
from django.test import Client, TestCase
from users.models.user_model import User
from website_admin.models import AuditLog
from .models import Release


class ChangelogTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create(username='release-editor', email='editor@example.test', password='unused', is_advanced=True)
        self.reader = User.objects.create(username='release-reader', email='reader@example.test', password='unused')
        self.login(self.reader)

    def login(self, user, client=None):
        session = (client or self.client).session
        session['user'] = user.username
        session.save()

    def data(self, **updates):
        value = dict(version='test-01', title='新增测试功能', title_en='New test feature', content='中文说明', content_en='English notes', kind='added', release_date='2026-12-09', is_published=True)
        value.update(updates)
        return value

    def send(self, method, url, data, client=None, **extra):
        return getattr(client or self.client, method)(url, data, content_type='application/json', **extra)

    def test_guests_are_blocked_and_ordinary_accounts_only_read_published_notes(self):
        Release.objects.create(**self.data(version='draft', is_published=False))
        item = Release.objects.create(**self.data())
        self.assertEqual(Client().get('/changelog/').status_code, 401)
        notes = self.client.get('/changelog/').json()['data']['items']
        self.assertIn(item.pk, [note['id'] for note in notes])
        self.assertNotIn('draft', [note['version'] for note in notes])
        self.assertEqual(self.send('post', '/management/records/releases/', self.data()).status_code, 403)
        self.assertEqual(self.client.get('/management/records/releases/').status_code, 403)
        self.assertEqual(self.send('post', '/changelog/', self.data()).status_code, 405)

    def test_admin_can_create_publish_unpublish_and_edit_with_audit(self):
        self.login(self.admin)
        response = self.send('post', '/management/records/releases/', self.data(is_published=False))
        self.assertEqual(response.status_code, 200, response.content)
        pk = response.json()['data']['id']; url = f'/management/records/releases/{pk}/'
        self.assertEqual(self.send('patch', url, {'is_published': True}).status_code, 200)
        self.assertEqual(self.send('patch', url, {'title': '修订标题', 'content_en': 'Revised notes'}).status_code, 200)
        self.assertEqual(Release.objects.get(pk=pk).title, '修订标题')
        self.assertEqual(self.send('patch', url, {'is_published': False}).status_code, 200)
        self.assertNotIn('test-01', [entry['version'] for entry in self.client.get('/changelog/').json()['data']['items']])
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.assertEqual(AuditLog.objects.filter(resource='releases', object_id=str(pk)).count(), 4)
        User.objects.filter(pk=self.admin.pk).update(is_advanced=False)
        self.assertEqual(self.send('patch', url, {'is_published': True}).status_code, 403)

    def test_publication_requires_both_languages_and_valid_fields(self):
        self.login(self.admin)
        for updates in [{'title_en': ''}, {'content_en': ''}, {'release_date': 'invalid'}, {'kind': 'unknown'}, {'version': 'v' * 61}, {'is_published': 'yes'}, {'user_id': self.reader.pk}]:
            response = self.send('post', '/management/records/releases/', self.data(**updates))
            self.assertEqual(response.status_code, 400, response.content)
        draft = self.send('post', '/management/records/releases/', self.data(title_en='', content_en='', is_published=False))
        self.assertEqual(draft.status_code, 200)
        self.assertEqual(self.send('patch', f"/management/records/releases/{draft.json()['data']['id']}/", {'is_published': True}).status_code, 400)

    def test_date_order_filters_search_and_pagination(self):
        Release.objects.all().delete()
        Release.objects.bulk_create([Release(**self.data(version=f'search-{i}', release_date=date(2025, 1, 1), kind='fixed')) for i in range(13)])
        data = self.client.get('/changelog/', {'q': 'search', 'kind': 'fixed', 'page': 2}).json()['data']
        self.assertEqual(data['total'], 13); self.assertEqual(len(data['items']), 3)
        self.assertEqual(data['items'][0]['version'], 'search-2')
        self.assertEqual(self.client.get('/changelog/', {'q': 'English notes'}).json()['data']['total'], 13)
        newest = Release.objects.create(**self.data(version='newest', release_date=date(2026, 12, 10)))
        Release.objects.create(**self.data(version='older', release_date=date(2020, 1, 1)))
        notes = self.client.get('/changelog/').json()['data']['items']
        self.assertEqual(notes[0]['id'], newest.pk)
        self.assertEqual(notes[0]['release_date'], '2026-12-10')
        for params in [{'kind': 'invalid'}, {'page': 'bad'}, {'page': 0}, {'page': 10**20}]:
            self.assertEqual(self.client.get('/changelog/', params).status_code, 400)

    def test_duplicate_versions_rejected_and_exact_dates_and_content_preserved(self):
        self.login(self.admin)
        content = '<script>alert(1)</script>\nA plain text note'
        data = self.data(content=content, release_date='2024-02-29')
        self.assertEqual(self.send('post', '/management/records/releases/', data).status_code, 200)
        self.assertIn(self.send('post', '/management/records/releases/', data).status_code, (400, 409))
        item = self.client.get('/changelog/', {'q': 'test-01'}).json()['data']['items'][0]
        self.assertEqual(item['release_date'], '2024-02-29'); self.assertEqual(item['content'], content)
        self.assertEqual(item['content_en'], 'English notes')
        self.assertIn('no-store', self.client.get('/changelog/')['Cache-Control'])

    def test_writes_require_csrf(self):
        client = Client(enforce_csrf_checks=True); self.login(self.admin, client)
        self.assertEqual(self.send('post', '/management/records/releases/', self.data(), client).status_code, 403)
        client.get('/csrf/')
        self.assertEqual(self.send('post', '/management/records/releases/', self.data(), client, HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value).status_code, 200)

    def test_initial_notes_are_bilingual_and_persisted(self):
        for version in ['2026.12.09-01', '2026.12.09-02']:
            note = Release.objects.get(version=version)
            self.assertTrue(note.is_published and note.title and note.title_en and note.content and note.content_en)
