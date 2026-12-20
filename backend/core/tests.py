from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from django.test import SimpleTestCase
from core.models import Profile, AuditEvent, Parameter
class SecurityTests(APITestCase):
    def setUp(self):
        self.admin=get_user_model().objects.create_user(username='admin',password='Example-password-587!')
        Profile.objects.create(user=self.admin,role='ADMIN')
        self.operator=get_user_model().objects.create_user(username='operator',password='Example-password-587!')
        Profile.objects.create(user=self.operator,role='RECEPTION')
    def test_authentication_and_roles(self):
        self.assertEqual(self.client.get('/api/users/').status_code,401)
        self.client.force_authenticate(self.operator)
        self.assertEqual(self.client.get('/api/users/').status_code,403)
    def test_inactive_login(self):
        self.operator.is_active=False; self.operator.save()
        response=self.client.post('/api/auth/login/',{'username':'operator','password':'Example-password-587!'})
        self.assertEqual(response.status_code,403)
        self.assertNotIn('token',response.data)
    def test_user_creation_and_audit(self):
        self.client.force_authenticate(self.admin)
        payload={'username':'new','password':'Example-password-587!','role':'DOCTOR'}
        response=self.client.post('/api/users/',payload)
        self.assertEqual(response.status_code,201)
        self.assertNotIn('password',response.data)
        self.assertEqual(AuditEvent.objects.count(),1)
        self.assertNotIn(payload['password'],str(AuditEvent.objects.first().details))
        self.assertEqual(self.client.post('/api/users/',payload).status_code,400)
    def test_parameter_validation_and_history(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.put('/api/parameters/',{'duration_minutes':0}).status_code,400)
        self.assertEqual(self.client.put('/api/parameters/',{'duration_minutes':45}).status_code,200)
        self.assertEqual(Parameter.objects.get(pk=1).duration_minutes,45)
        self.assertEqual(AuditEvent.objects.first().details,{'before':30,'after':45})
    def test_audit_read_only_and_filters(self):
        AuditEvent.objects.create(actor=self.admin,action='TEST',entity='user',entity_id='1')
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get('/api/audit/?action=OTHER').data['count'],0)
        self.assertEqual(self.client.post('/api/audit/',{}).status_code,405)
        self.assertEqual(self.client.delete('/api/audit/').status_code,405)
        self.client.force_authenticate(self.operator)
        self.assertEqual(self.client.get('/api/audit/').status_code,403)
    def test_deactivation_revokes_token(self):
        response=self.client.post('/api/auth/login/',{'username':'operator','password':'Example-password-587!'})
        token=response.data['token']
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.patch(f'/api/users/{self.operator.pk}/',{'is_active':False}).status_code,200)
        from rest_framework.test import APIClient
        self.client=APIClient()
        self.client.credentials(HTTP_AUTHORIZATION='Token '+token)
        self.assertEqual(self.client.get('/api/users/').status_code,401)


    def test_weak_password_is_rejected(self):
        self.client.force_authenticate(self.admin)
        response=self.client.post('/api/users/',{'username':'weak','password':'123','role':'DOCTOR'})
        self.assertEqual(response.status_code,400)
        self.assertFalse(get_user_model().objects.filter(username='weak').exists())
    def test_user_transaction_rolls_back_on_audit_failure(self):
        from unittest.mock import patch
        from core import services
        with patch('core.repositories.audit',side_effect=RuntimeError('synthetic failure')):
            with self.assertRaises(RuntimeError):
                services.save_user(self.admin,{'username':'rollback','password':'Example-password-587!','role':'DOCTOR'})
        self.assertFalse(get_user_model().objects.filter(username='rollback').exists())
    def test_parameter_database_constraint(self):
        from django.db import transaction, IntegrityError
        with self.assertRaises(IntegrityError):
            with transaction.atomic(): Parameter.objects.create(duration_minutes=0)
    def test_operator_cannot_modify_sensitive_resources(self):
        self.client.force_authenticate(self.operator)
        self.assertEqual(self.client.put('/api/parameters/',{'duration_minutes':40}).status_code,403)
        self.assertEqual(self.client.patch(f'/api/users/{self.admin.pk}/',{'role':'RECEPTION'}).status_code,403)
    def test_invalid_audit_filter(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get('/api/audit/?actor_id=invalid').status_code,400)
        self.assertEqual(self.client.get('/api/audit/?since=2026-12-20T00:00:00Z&until=2026-12-01T00:00:00Z').status_code,400)
    def test_schema_and_swagger(self):
        self.assertEqual(self.client.get('/api/schema/').status_code,200)
        self.assertEqual(self.client.get('/api/docs/').status_code,200)
    def test_password_change_revokes_token(self):
        from rest_framework.authtoken.models import Token
        from core import services
        Token.objects.create(user=self.operator)
        services.save_user(self.admin,{'password':'Other-password-928!'},self.operator.pk)
        self.assertFalse(Token.objects.filter(user=self.operator).exists())
    def test_unknown_user(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get('/api/users/999999/').status_code,404)

    def test_complete_parameter_payload_is_persisted_and_audited(self):
        self.client.force_authenticate(self.admin)
        data = {"duration_minutes": 40, "opening_time": "08:00", "closing_time": "17:30",
                "currency": "USD", "timezone_name": "America/Guayaquil"}
        response = self.client.put("/api/parameters/", data, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        stored = self.client.get("/api/parameters/").data
        self.assertEqual(stored["closing_time"], "17:30:00")
        self.assertEqual(stored["timezone_name"], data["timezone_name"])
        self.assertEqual(AuditEvent.objects.first().details["changes"]["closing_time"]["after"], "17:30:00")

    def test_parameter_rejects_reversed_hours_and_nonexistent_time_zone(self):
        self.client.force_authenticate(self.admin)
        base = {"duration_minutes": 40, "opening_time": "08:00", "closing_time": "17:30",
                "currency": "USD", "timezone_name": "America/Guayaquil"}
        for invalid in ({"closing_time": "07:00"}, {"timezone_name": "Invalid/Example"}, {"currency": "us"}):
            with self.subTest(invalid=invalid):
                self.assertEqual(self.client.put("/api/parameters/", base | invalid, format="json").status_code, 400)

    def test_contabilidad_can_be_assigned_but_not_administer_users(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post("/api/users/", {"username": "contador", "password": "Example-password-587!",
                                                   "role": "ACCOUNTING"}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.client.force_authenticate(get_user_model().objects.get(username="contador"))
        self.assertEqual(self.client.get("/api/users/").status_code, 403)


class ProductionSettingsTests(SimpleTestCase):
    def load_settings(self, **values):
        from pathlib import Path
        from runpy import run_path
        from unittest.mock import patch
        with patch.dict('os.environ', values, clear=True):
            return run_path(str(Path(__file__).resolve().parents[1]/'config'/'settings.py'))

    def test_production_hardening_requires_explicit_secret_and_hosts(self):
        from django.core.exceptions import ImproperlyConfigured
        with self.assertRaises(ImproperlyConfigured):
            self.load_settings(DJANGO_ENV='production')
        with self.assertRaises(ImproperlyConfigured):
            self.load_settings(DJANGO_ENV='production', DJANGO_DEBUG='1',
                               DJANGO_SECRET_KEY='sample-input-only-'+'abcd'*12, DJANGO_ALLOWED_HOSTS='backend.example')

    def test_production_forces_https_without_implicit_proxy_trust(self):
        config = self.load_settings(DJANGO_ENV='production', DJANGO_SECRET_KEY='sample-input-only-'+'abcd'*12,
                                    DJANGO_ALLOWED_HOSTS='backend.example', POSTGRES_PASSWORD='example-for-test-only')
        self.assertTrue(config['SECURE_SSL_REDIRECT'])
        self.assertGreaterEqual(config['SECURE_HSTS_SECONDS'], 31536000)
        self.assertIsNone(config['SECURE_PROXY_SSL_HEADER'])
        self.assertTrue(config['CSRF_COOKIE_SECURE'])

    def test_production_requires_explicit_database_credentials_and_validates_remote_tls(self):
        from django.core.exceptions import ImproperlyConfigured
        config = {'DJANGO_ENV':'production', 'DJANGO_SECRET_KEY':'sample-input-only-'+'abcd'*12,
                  'DJANGO_ALLOWED_HOSTS':'backend.example'}
        with self.assertRaises(ImproperlyConfigured):
            self.load_settings(**config)
        with self.assertRaises(ImproperlyConfigured):
            self.load_settings(**config, POSTGRES_PASSWORD='example-for-test-only', POSTGRES_HOST='db.example')
        settings = self.load_settings(**config, POSTGRES_PASSWORD='example-for-test-only', POSTGRES_HOST='db.example',
                                      POSTGRES_SSLMODE='verify-full', POSTGRES_SSLROOTCERT='/etc/certs/db-ca.pem')
        self.assertEqual(settings['DATABASES']['default']['OPTIONS'],
                         {'sslmode':'verify-full','sslrootcert':'/etc/certs/db-ca.pem'})
