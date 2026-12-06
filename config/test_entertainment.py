import json
from django.test import TestCase
from users.models.user_model import User
from config import views


class EntertainmentMenuTests(TestCase):
    def test_older_settings_gain_new_group_without_reordering_existing_items(self):
        payload = views._normalize_settings_payload({'top_level_order': ['tools', 'media', 'blog']})
        self.assertIn('entertainment', payload['top_level_order'])
        self.assertEqual([x for x in payload['top_level_order'] if x in ['tools', 'media', 'blog']], ['tools', 'media', 'blog'])
        self.assertEqual(payload['submenu_orders']['entertainment'], ['calligraphy', 'sealCarving'])

    def test_custom_entertainment_order_round_trips_through_database(self):
        User.objects.create(username='arts-reader', email='arts@example.test', password='unused', is_advanced=True)
        session = self.client.session
        session['user'] = 'arts-reader'
        session.save()
        response = self.client.post('/site-settings/save/', json.dumps({
            'top_level_order': ['entertainment', 'media', 'tools', 'appLauncher'],
            'submenu_orders': {'entertainment': ['sealCarving', 'calligraphy']},
        }), content_type='application/json')
        self.assertEqual(response.status_code, 200)
        saved = self.client.get('/site-settings/').json()['data']
        self.assertEqual(saved['top_level_order'][0], 'entertainment')
        self.assertIn('appLauncher', saved['top_level_order'])
        self.assertEqual(saved['submenu_orders']['entertainment'], ['sealCarving', 'calligraphy'])
