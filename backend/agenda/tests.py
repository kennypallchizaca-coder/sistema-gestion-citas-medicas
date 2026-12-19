from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase
from django.utils import timezone

from .models import Cita, Disponibilidad


class ValidacionIntervalosTests(SimpleTestCase):
    def test_fin_debe_ser_posterior_al_inicio(self):
        inicio = timezone.now()
        for modelo in (Cita, Disponibilidad):
            with self.subTest(modelo=modelo.__name__):
                instancia = modelo(inicio=inicio, fin=inicio - timedelta(minutes=1))
                with self.assertRaises(ValidationError):
                    instancia.clean()

    def test_intervalo_valido(self):
        inicio = timezone.now()
        for modelo in (Cita, Disponibilidad):
            with self.subTest(modelo=modelo.__name__):
                modelo(inicio=inicio, fin=inicio + timedelta(minutes=30)).clean()


from datetime import date
from django.db import IntegrityError, transaction
from django.test import TestCase
from registros.models import Medico, Paciente


class RestriccionesAgendaTests(TestCase):
    def setUp(self):
        self.inicio = timezone.now()
        self.medico = Medico.objects.create(documento='1', nombres='Médico', rol='Medico', especialidad='General', identificador_profesional='1')
        self.otro_medico = Medico.objects.create(documento='2', nombres='Otro', rol='Medico', especialidad='General', identificador_profesional='2')
        self.paciente = Paciente.objects.create(tipo_documento='CEDULA', numero_documento='1', nombres='Paciente', fecha_nacimiento=date(2000, 1, 1), contacto='')
        self.otro_paciente = Paciente.objects.create(tipo_documento='CEDULA', numero_documento='2', nombres='Otro', fecha_nacimiento=date(2000, 1, 1), contacto='')

    def crear_cita(self, **cambios):
        datos = dict(medico=self.medico, paciente=self.paciente, inicio=self.inicio,
                     fin=self.inicio + timedelta(minutes=30), duracion_minutos=30, motivo='Control')
        datos.update(cambios)
        return Cita.objects.create(**datos)

    def test_restricciones_de_solapamiento_y_cancelacion(self):
        self.crear_cita()
        for cambios in ({'paciente': self.otro_paciente}, {'medico': self.otro_medico}):
            with self.subTest(cambios=cambios), self.assertRaises(IntegrityError), transaction.atomic():
                self.crear_cita(**cambios)
        self.crear_cita(estado=Cita.Estado.CANCELADA)
        self.crear_cita(inicio=self.inicio + timedelta(minutes=30), fin=self.inicio + timedelta(minutes=60))

    def test_restricciones_de_intervalo_y_duracion(self):
        for cambios in ({'fin': self.inicio}, {'duracion_minutos': 0}, {'estado': 'INVALIDO'}):
            with self.subTest(cambios=cambios), self.assertRaises(IntegrityError), transaction.atomic():
                self.crear_cita(**cambios)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Disponibilidad.objects.create(medico=self.medico, inicio=self.inicio, fin=self.inicio, tipo=Disponibilidad.Tipo.ATENCION)


from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient
from core.models import AuditEvent, Profile


class DisponibilidadAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.usuario = get_user_model().objects.create_user(username='recepcion', password='password')
        Profile.objects.create(user=self.usuario, role=Profile.Role.RECEPTION)
        self.token = Token.objects.create(user=self.usuario)
        self.medico = Medico.objects.create(documento='med1', nombres='Médico', rol='Medico', especialidad='General', identificador_profesional='med1')
        self.paciente = Paciente.objects.create(tipo_documento='CEDULA', numero_documento='pac1', nombres='Paciente', fecha_nacimiento=date(2000, 1, 1), contacto='')
        self.inicio = timezone.now().replace(microsecond=0)
        self.url = '/api/agenda/disponibilidades/'
        self.datos = {'medico': self.medico.pk, 'inicio': self.inicio.isoformat(), 'fin': (self.inicio + timedelta(hours=1)).isoformat(), 'tipo': 'ATENCION'}

    def autenticar(self):
        self.client.credentials(HTTP_AUTHORIZATION='Token ' + self.token.key)

    def test_autenticacion_permisos_y_auditoria(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.autenticar()
        respuesta = self.client.post(self.url, self.datos, format='json')
        self.assertEqual(respuesta.status_code, 201)
        self.assertTrue(AuditEvent.objects.filter(actor=self.usuario, action='DISPONIBILIDAD_CREADA', entity_id=str(respuesta.data['id'])).exists())
        self.usuario.profile.role = Profile.Role.CASHIER
        self.usuario.profile.save()
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, self.datos, format='json').status_code, 403)

    def test_validaciones_y_bloqueo_de_citas_pendientes(self):
        self.autenticar()
        datos = dict(self.datos, fin=self.datos['inicio'])
        self.assertEqual(self.client.post(self.url, datos, format='json').status_code, 400)
        Cita.objects.create(medico=self.medico, paciente=self.paciente, inicio=self.inicio, fin=self.inicio + timedelta(minutes=30), duracion_minutos=30, motivo='Control')
        datos = dict(self.datos, tipo='BLOQUEO')
        self.assertEqual(self.client.post(self.url, datos, format='json').status_code, 400)
        self.assertFalse(Disponibilidad.objects.exists())
        self.assertFalse(AuditEvent.objects.exists())
        datos['inicio'] = (self.inicio + timedelta(minutes=30)).isoformat()
        self.assertEqual(self.client.post(self.url, datos, format='json').status_code, 201)

    def test_actualizar_y_eliminar_auditados(self):
        self.autenticar()
        creado = self.client.post(self.url, self.datos, format='json').data
        url = f'{self.url}{creado["id"]}/'
        self.assertEqual(self.client.patch(url, {'tipo': 'BLOQUEO'}, format='json').status_code, 200)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(AuditEvent.objects.filter(entity_id=str(creado['id'])).count(), 3)

    def test_edicion_no_puede_crear_bloqueo_sobre_cita(self):
        self.autenticar()
        creado = self.client.post(self.url, self.datos, format='json').data
        Cita.objects.create(medico=self.medico, paciente=self.paciente, inicio=self.inicio, fin=self.inicio + timedelta(minutes=30), duracion_minutos=30, motivo='Control')
        respuesta = self.client.patch(f'{self.url}{creado["id"]}/', {'tipo': 'BLOQUEO'}, format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(Disponibilidad.objects.get(pk=creado['id']).tipo, 'ATENCION')
        self.assertEqual(AuditEvent.objects.count(), 1)

    def test_medico_inexistente_y_tipo_invalido(self):
        self.autenticar()
        self.assertEqual(self.client.post(self.url, dict(self.datos, medico=99999), format='json').status_code, 400)
        self.assertEqual(self.client.post(self.url, dict(self.datos, tipo='INVALIDO'), format='json').status_code, 400)
        self.assertEqual(self.client.patch(f'{self.url}99999/', {'tipo': 'BLOQUEO'}, format='json').status_code, 404)

    def test_no_permite_cambiar_medico_en_edicion(self):
        self.autenticar()
        creado = self.client.post(self.url, self.datos, format='json').data
        respuesta = self.client.patch(f'{self.url}{creado["id"]}/', {'medico': 999}, format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(Disponibilidad.objects.get(pk=creado['id']).medico_id, self.medico.pk)
