"""Pruebas de Core.

>>> services._audit_value(time(9))
'09:00:00'
>>> services._audit_value(45)
45
"""
import doctest
from datetime import time
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.core.management.base import CommandError
from django.test import SimpleTestCase
from rest_framework.exceptions import AuthenticationFailed, NotFound, ValidationError

from core import services
from core.management.commands.seed_demo import Command
from core.serializers import ParameterSerializer, AuditFilter


class CoreServicesTests(SimpleTestCase):
    @patch("core.services.repo.audit")
    @patch("core.services.Token.objects.get_or_create")
    @patch("core.services.authenticate", return_value=None)
    def test_login_invalido_no_emite_token(self, authenticate, token, audit):
        with self.assertRaises(AuthenticationFailed):
            services.login("usuario", "incorrecta")
        authenticate.assert_called_once_with(username="usuario", password="incorrecta")
        token.assert_not_called()
        audit.assert_not_called()

    @patch("core.services.repo.audit")
    @patch("core.services.Token.objects.get_or_create")
    @patch("core.services.authenticate")
    def test_login_valido_devuelve_token_y_audita(self, authenticate, token, audit):
        user = SimpleNamespace(pk=7)
        authenticate.return_value = user
        token.return_value = (SimpleNamespace(key="token-ficticio"), True)
        self.assertEqual(services.login("usuario", "ejemplo"), "token-ficticio")
        token.assert_called_once_with(user=user)
        audit.assert_called_once_with(user, "LOGIN", "user", 7)

    @patch("core.services.repo.audit")
    @patch("core.services.repo.User")
    def test_usuario_nuevo_sin_clave_no_se_guarda(self, user_model, audit):
        with self.assertRaises(ValidationError) as error:
            services.save_user.__wrapped__(object(), {"username": "nuevo"})
        self.assertEqual(str(error.exception.detail["password"]), "Campo obligatorio.")
        user_model.return_value.save.assert_not_called()
        audit.assert_not_called()

    @patch("core.services.repo.audit")
    @patch("core.services.repo.revoke_tokens")
    @patch("core.services.transaction.atomic")
    @patch("core.services.validate_password")
    @patch("core.services.repo.locked_user")
    def test_cambio_clave_revoca_token_y_audita(self, locked, validate, atomic, revoke, audit):
        actor = object()
        user = MagicMock(pk=8, is_active=True)
        locked.return_value = user
        password = "clave-ficticia-2026!"
        result = services.save_user.__wrapped__(actor, {"password": password}, 8)
        self.assertIs(result, user)
        locked.assert_called_once_with(8)
        validate.assert_called_once_with(password, user)
        user.set_password.assert_called_once_with(password)
        user.save.assert_called_once_with()
        revoke.assert_called_once_with(user)
        audit.assert_called_once_with(actor, "USER_UPDATED", "user", 8,
                                      {"fields": [], "role": None, "password_changed": True})

    @patch("core.services.repo.user_by_id", side_effect=services.repo.User.DoesNotExist)
    def test_usuario_inexistente(self, lookup):
        with self.assertRaises(NotFound):
            services.get_user(99)
        lookup.assert_called_once_with(99)

    @patch("core.services.repo.audit")
    @patch("core.services.repo.lock_parameter")
    def test_duracion_no_positiva_no_accede_a_datos(self, lock, audit):
        for duration in (0, -1):
            with self.subTest(duration=duration):
                with self.assertRaises(ValidationError) as error:
                    services.change_parameter.__wrapped__(object(), duration)
                self.assertEqual(str(error.exception.detail["duration_minutes"]), "Debe ser positiva.")
        lock.assert_not_called()
        audit.assert_not_called()

    @patch("core.services.repo.audit")
    @patch("core.services.repo.lock_parameter")
    @patch("caja.repositories.existen_comprobantes", return_value=True)
    def test_moneda_no_cambia_con_comprobantes(self, comprobantes, lock, audit):
        value = MagicMock(currency="USD", duration_minutes=30)
        lock.return_value = value
        with self.assertRaises(ValidationError) as error:
            services.change_parameter.__wrapped__(object(), 45, currency="EUR")
        self.assertIn("currency", error.exception.detail)
        comprobantes.assert_called_once_with()
        self.assertEqual(value.currency, "USD")
        self.assertEqual(value.duration_minutes, 30)
        value.save.assert_not_called()
        audit.assert_not_called()

    @patch("core.services.repo.audit")
    @patch("core.services.repo.lock_parameter")
    def test_parametro_valido_guarda_y_audita_cambio(self, lock, audit):
        actor = object()
        value = MagicMock(pk=1, duration_minutes=30, opening_time=time(8))
        lock.return_value = value
        result = services.change_parameter.__wrapped__(actor, 45, opening_time=time(9))
        self.assertIs(result, value)
        self.assertEqual(value.duration_minutes, 45)
        self.assertEqual(value.opening_time, time(9))
        value.save.assert_called_once_with()
        audit.assert_called_once_with(actor, "PARAMETER_UPDATED", "parameter", 1,
            {"before": 30, "after": 45, "changes": {
                "opening_time": {"before": "08:00:00", "after": "09:00:00"}}})

    @patch("core.services.repo.events")
    def test_auditoria_aplica_filtros(self, events):
        first = events.return_value
        second = first.filter.return_value
        third = second.filter.return_value
        result = services.audit_events({"actor_id": 2, "action": "LOGIN", "entity": "user"})
        first.filter.assert_called_once_with(actor_id=2)
        second.filter.assert_called_once_with(action="LOGIN")
        third.filter.assert_called_once_with(entity="user")
        self.assertIs(result, third.filter.return_value)


class CoreValidationTests(SimpleTestCase):
    def test_horario_requiere_ambas_horas(self):
        serializer = ParameterSerializer(data={"duration_minutes": 30, "opening_time": "09:00"})
        self.assertFalse(serializer.is_valid())
        self.assertEqual(str(serializer.errors["non_field_errors"][0]),
                         "Envíe juntas las horas de apertura y cierre.")

    def test_rango_auditoria_invertido(self):
        serializer = AuditFilter(data={"since": "2026-12-27T10:00:00Z",
                                       "until": "2026-12-26T10:00:00Z"})
        self.assertFalse(serializer.is_valid())
        self.assertEqual(str(serializer.errors["non_field_errors"][0]),
                         "El rango temporal está invertido.")

    @patch.dict("os.environ", {"DEMO_ADMIN_PASSWORD": ""})
    @patch.object(Command, "seed")
    def test_seed_sin_clave_no_crea_administrador(self, seed):
        with self.assertRaisesMessage(CommandError, "Defina DEMO_ADMIN_PASSWORD."):
            Command().handle()
        seed.assert_not_called()


def load_tests(loader, tests, pattern):
    tests.addTests(doctest.DocTestSuite())
    return tests
