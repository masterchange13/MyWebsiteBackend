from datetime import timedelta
from django.test import TestCase, Client
from django.utils import timezone
from users.models.user_model import User
from .models import ResearchEntry, ResearchProgress


class ResearchTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(username='research-reader', password='unused', email='r@example.test')
        self.other = User.objects.create(username='other-reader', password='unused', email='o@example.test')
        session = self.client.session; session['user'] = self.user.username; session.save()

    def create(self, **updates):
        data = {'kind': 'paper', 'title': 'Reading note', 'status': 'doing', 'fields': {'question': 'A question', 'url': 'https://example.org/paper'}}
        data.update(updates)
        return self.client.post('/research/entries/', data, content_type='application/json')

    def test_login_is_required_and_ordinary_accounts_can_use_research(self):
        self.assertEqual(Client().get('/research/overview/').status_code, 401)
        self.assertFalse(self.user.is_advanced)
        self.assertEqual(self.client.get('/research/overview/').status_code, 200)
        self.assertEqual(self.create().status_code, 201)

    def test_paper_plan_and_experiment_templates_are_stored(self):
        for kind, fields in [('paper', {'method': 'Comparison'}), ('plan', {'steps': 'First task'}), ('experiment', {'results': 'Raw observations'})]:
            response = self.create(kind=kind, fields=fields)
            self.assertEqual(response.status_code, 201, response.content)
            self.assertEqual(response.json()['data']['fields'], fields)
        data = self.client.get('/research/overview/').json()['data']['counts']
        self.assertEqual([data[key] for key in ('paper', 'plan', 'experiment')], [1, 1, 1])

    def test_records_are_private_even_when_another_users_id_is_supplied(self):
        foreign = ResearchEntry.objects.create(user=self.other, title='Private', kind='paper')
        self.assertEqual(self.client.get('/research/entries/').json()['data']['total'], 0)
        for method in ('get', 'patch', 'delete'):
            response = getattr(self.client, method)(f'/research/entries/{foreign.pk}/', {'version': 1, 'title': 'tamper'}, content_type='application/json') if method != 'get' else self.client.get(f'/research/entries/{foreign.pk}/')
            self.assertEqual(response.status_code, 404)
        self.assertEqual(self.create(user_id=self.other.pk).status_code, 400)
        self.assertEqual(self.client.get('/research/overview/').json()['data']['counts']['paper'], 0)

    def test_updates_and_deletes_require_the_current_version(self):
        item = self.create().json()['data']
        url = f"/research/entries/{item['id']}/"
        data = {'title': 'Updated', 'fields': {'findings': 'Result'}, 'status': 'done', 'version': 1}
        response = self.client.patch(url, data, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['data']['version'], 2)
        self.assertEqual(self.client.patch(url, data, content_type='application/json').status_code, 409)
        self.assertEqual(self.client.delete(url, {'version': 1}, content_type='application/json').status_code, 409)
        self.assertEqual(self.client.delete(url, {'version': 2}, content_type='application/json').status_code, 200)

    def test_invalid_fields_and_urls_are_rejected(self):
        for data in [dict(kind='unknown'), dict(title=''), dict(fields=[]), dict(fields={'url': 'javascript:alert(1)'}), dict(fields={'url': 'https://user:pw@example.org'}), dict(fields={'unknown': 'field'}), dict(due_date='not-a-date'), dict(due_date=[]), dict(fields={'method': 'x' * 20001})]:
            self.assertEqual(self.create(**data).status_code, 400, data.keys())

    def test_filters_and_pagination(self):
        ResearchEntry.objects.bulk_create([ResearchEntry(user=self.user, kind='paper', title=f'Paper {i}') for i in range(23)])
        self.create(kind='plan', title='Plan', fields={})
        page = self.client.get('/research/entries/', {'kind': 'paper', 'page': 2}).json()['data']
        self.assertEqual(page['total'], 23); self.assertEqual(len(page['items']), 3)
        self.assertEqual(self.client.get('/research/entries/', {'q': 'Plan'}).json()['data']['total'], 1)

    def test_progress_is_idempotent_persistent_and_account_scoped(self):
        for _ in range(2):
            self.assertEqual(self.client.post('/research/progress/question/').status_code, 200)
        self.assertEqual(ResearchProgress.objects.filter(user=self.user).count(), 1)
        ResearchProgress.objects.create(user=self.other, lesson='literature')
        self.assertEqual(self.client.get('/research/overview/').json()['data']['completed'], ['question'])
        self.client.delete('/research/progress/question/')
        self.assertEqual(self.client.get('/research/overview/').json()['data']['completed'], [])
        self.assertEqual(self.client.post('/research/progress/unknown/').status_code, 404)

    def test_overdue_only_counts_unfinished_plans(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        for kind, status in [('plan', 'todo'), ('plan', 'done'), ('paper', 'todo')]:
            ResearchEntry.objects.create(user=self.user, kind=kind, title='Due', status=status, due_date=yesterday)
        self.assertEqual(self.client.get('/research/overview/').json()['data']['counts']['overdue'], 1)

    def test_writes_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        session = client.session; session['user'] = self.user.username; session.save()
        self.assertEqual(client.post('/research/progress/question/').status_code, 403)
        client.get('/csrf/')
        self.assertEqual(client.post('/research/progress/question/', HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value).status_code, 200)
