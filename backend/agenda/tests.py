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


class ReservaAPITests(TestCase):
    def setUp(self):
        from core.models import Parameter
        self.usuario = get_user_model().objects.create_user(username='reserva')
        Profile.objects.create(user=self.usuario, role=Profile.Role.RECEPTION)
        self.token = Token.objects.create(user=self.usuario)
        self.client = APIClient()
        self.medico = Medico.objects.create(documento='r1', nombres='Médico', rol='Medico', especialidad='General', identificador_profesional='r1')
        self.paciente = Paciente.objects.create(tipo_documento='CEDULA', numero_documento='rp1', nombres='Paciente', fecha_nacimiento=date(2000, 1, 1), contacto='')
        self.inicio = timezone.now().replace(microsecond=0) + timedelta(days=1)
        Disponibilidad.objects.create(medico=self.medico, inicio=self.inicio, fin=self.inicio + timedelta(hours=2), tipo='ATENCION')
        Parameter.objects.create(pk=1, duration_minutes=30)
        self.url = '/api/agenda/citas/'
        self.datos = {'medico': self.medico.pk, 'paciente': self.paciente.pk, 'inicio': self.inicio.isoformat(), 'motivo': 'Control'}

    def autenticar(self):
        self.client.credentials(HTTP_AUTHORIZATION='Token ' + self.token.key)

    def test_reserva_respeta_horario_general_en_zona_configurada(self):
        from datetime import datetime, time, timezone as utc
        from core.models import Parameter
        self.autenticar()
        Parameter.objects.filter(pk=1).update(opening_time=time(8), closing_time=time(17),
                                              timezone_name='America/Guayaquil')
        inicio = datetime(2028, 3, 12, 12, 30, tzinfo=utc.utc)
        Disponibilidad.objects.all().update(inicio=inicio, fin=inicio+timedelta(hours=3))
        fuera = self.client.post(self.url, dict(self.datos, inicio=inicio.isoformat()), format='json')
        self.assertEqual(fuera.status_code, 400, fuera.data)
        dentro = self.client.post(self.url, dict(self.datos, inicio=(inicio+timedelta(minutes=30)).isoformat()), format='json')
        self.assertEqual(dentro.status_code, 201, dentro.data)

    def test_reserva_y_auditoria(self):
        self.assertEqual(self.client.post(self.url, self.datos, format='json').status_code, 401)
        self.autenticar()
        respuesta = self.client.post(self.url, self.datos, format='json')
        self.assertEqual(respuesta.status_code, 201)
        cita = Cita.objects.get(pk=respuesta.data['id'])
        self.assertEqual(cita.fin, self.inicio + timedelta(minutes=30))
        self.assertEqual(cita.duracion_minutos, 30)
        self.assertTrue(AuditEvent.objects.filter(actor=self.usuario, action='CITA_CREADA', entity_id=str(cita.pk)).exists())
        self.assertEqual(self.client.post(self.url, self.datos, format='json').status_code, 409)
        self.assertEqual(AuditEvent.objects.filter(action='CITA_CREADA').count(), 1)

    def test_permiso_e_identificadores(self):
        self.autenticar()
        self.usuario.profile.role = Profile.Role.CASHIER
        self.usuario.profile.save()
        self.assertEqual(self.client.post(self.url, self.datos, format='json').status_code, 403)
        self.usuario.profile.role = Profile.Role.RECEPTION
        self.usuario.profile.save()
        for datos in (dict(self.datos, paciente=99999), dict(self.datos, medico=99999), dict(self.datos, motivo='')):
            self.assertEqual(self.client.post(self.url, datos, format='json').status_code, 400)
        self.medico.activo = False
        self.medico.save()
        self.assertEqual(self.client.post(self.url, self.datos, format='json').status_code, 400)

    def test_disponibilidad_y_bloqueo(self):
        self.autenticar()
        datos = dict(self.datos, inicio=(self.inicio + timedelta(hours=2)).isoformat())
        self.assertEqual(self.client.post(self.url, datos, format='json').status_code, 400)
        Disponibilidad.objects.create(medico=self.medico, inicio=self.inicio + timedelta(minutes=15), fin=self.inicio + timedelta(minutes=45), tipo='BLOQUEO')
        self.assertEqual(self.client.post(self.url, self.datos, format='json').status_code, 400)
        self.assertFalse(Cita.objects.exists())

    def test_conflicto_paciente_con_otro_medico(self):
        self.autenticar()
        otro = Medico.objects.create(documento='r2', nombres='Otro', rol='Medico', especialidad='General', identificador_profesional='r2')
        Disponibilidad.objects.create(medico=otro, inicio=self.inicio, fin=self.inicio + timedelta(hours=1), tipo='ATENCION')
        self.assertEqual(self.client.post(self.url, self.datos, format='json').status_code, 201)
        self.assertEqual(self.client.post(self.url, dict(self.datos, medico=otro.pk), format='json').status_code, 409)


from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.db import close_old_connections, connection
from django.test import TransactionTestCase, skipUnlessDBFeature


class ReservasSimultaneasTests(TransactionTestCase):
    def setUp(self):
        from core.models import Parameter
        self.usuario = get_user_model().objects.create_user(username='concurrente')
        Profile.objects.create(user=self.usuario, role=Profile.Role.RECEPTION)
        self.token = Token.objects.create(user=self.usuario).key
        self.medicos = [Medico.objects.create(documento=f'c{i}', nombres='Médico', rol='Medico', especialidad='General', identificador_profesional=f'c{i}') for i in range(2)]
        self.pacientes = [Paciente.objects.create(tipo_documento='CEDULA', numero_documento=f'c{i}', nombres='Paciente', fecha_nacimiento=date(2000, 1, 1), contacto='') for i in range(2)]
        self.inicio = timezone.now().replace(microsecond=0) + timedelta(days=1)
        for medico in self.medicos:
            Disponibilidad.objects.create(medico=medico, inicio=self.inicio, fin=self.inicio + timedelta(hours=1), tipo='ATENCION')
        Parameter.objects.create(pk=1, duration_minutes=30)

    def _ejecutar(self, entradas):
        barrera = Barrier(2, timeout=10)
        def enviar(datos):
            close_old_connections()
            try:
                cliente = APIClient()
                cliente.credentials(HTTP_AUTHORIZATION='Token ' + self.token)
                barrera.wait()
                return cliente.post('/api/agenda/citas/', datos, format='json').status_code
            finally:
                close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as executor:
            return list(executor.map(enviar, entradas))

    @skipUnlessDBFeature('has_select_for_update')
    def test_mismo_medico_y_mismo_paciente(self):
        self.assertEqual(connection.vendor, 'postgresql')
        inicio = self.inicio.isoformat()
        for caso in ('medico', 'paciente'):
            with self.subTest(caso=caso):
                Cita.objects.all().delete()
                datos = [dict(medico=self.medicos[i if caso == 'paciente' else 0].pk,
                              paciente=self.pacientes[i if caso == 'medico' else 0].pk,
                              inicio=inicio, motivo='Control') for i in range(2)]
                self.assertEqual(sorted(self._ejecutar(datos)), [201, 409])
                self.assertEqual(Cita.objects.count(), 1)

    @skipUnlessDBFeature('has_select_for_update')
    def test_reserva_y_bloqueo_simultaneos(self):
        self.assertEqual(connection.vendor, 'postgresql')
        barrera = Barrier(2, timeout=10)
        cita = {'medico': self.medicos[0].pk, 'paciente': self.pacientes[0].pk,
                'inicio': self.inicio.isoformat(), 'motivo': 'Control'}
        bloqueo = {'medico': self.medicos[0].pk, 'inicio': self.inicio.isoformat(),
                   'fin': (self.inicio + timedelta(minutes=30)).isoformat(), 'tipo': 'BLOQUEO'}

        def enviar(operacion):
            close_old_connections()
            try:
                cliente = APIClient()
                cliente.credentials(HTTP_AUTHORIZATION='Token ' + self.token)
                barrera.wait()
                ruta, datos = operacion
                return cliente.post(ruta, datos, format='json').status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(enviar, [('/api/agenda/citas/', cita),
                                                     ('/api/agenda/disponibilidades/', bloqueo)]))
        self.assertEqual(sorted(resultados), [201, 400])
        self.assertEqual(Cita.objects.count() + Disponibilidad.objects.filter(tipo='BLOQUEO').count(), 1)


class CambiosCitaAPITests(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user(username='cambios')
        Profile.objects.create(user=self.usuario, role=Profile.Role.RECEPTION)
        self.token = Token.objects.create(user=self.usuario)
        self.client = APIClient()
        self.medico = Medico.objects.create(documento='cam1', nombres='Médico', rol='Medico', especialidad='General', identificador_profesional='cam1')
        self.paciente = Paciente.objects.create(tipo_documento='CEDULA', numero_documento='cam1', nombres='Paciente', fecha_nacimiento=date(2000, 1, 1), contacto='')
        self.inicio = (timezone.now() + timedelta(days=1)).replace(microsecond=0)
        Disponibilidad.objects.create(medico=self.medico, inicio=self.inicio, fin=self.inicio + timedelta(hours=4), tipo='ATENCION')
        self.cita = Cita.objects.create(medico=self.medico, paciente=self.paciente, inicio=self.inicio, fin=self.inicio + timedelta(minutes=30), duracion_minutos=30, motivo='Control')
        self.reprogramar = f'/api/agenda/citas/{self.cita.pk}/reprogramar/'
        self.cancelar = f'/api/agenda/citas/{self.cita.pk}/cancelar/'
        self.datos = {'medico': self.medico.pk, 'inicio': (self.inicio + timedelta(hours=1)).isoformat(), 'motivo': 'Cambio de horario'}

    def auth(self):
        self.client.credentials(HTTP_AUTHORIZATION='Token ' + self.token.key)

    def test_reprogramar_fuera_de_horario_no_altera_cita_original(self):
        from datetime import datetime, time, timezone as utc
        from core.models import Parameter
        self.auth()
        Parameter.objects.update_or_create(pk=1, defaults={'opening_time':time(8), 'closing_time':time(17),
                                                         'timezone_name':'America/Guayaquil'})
        destino = datetime(2028, 3, 12, 21, 45, tzinfo=utc.utc)
        Disponibilidad.objects.all().update(inicio=destino, fin=destino+timedelta(hours=1))
        respuesta = self.client.post(self.reprogramar, dict(self.datos, inicio=destino.isoformat()), format='json')
        self.assertEqual(respuesta.status_code, 400, respuesta.data)
        self.cita.refresh_from_db()
        self.assertEqual(self.cita.inicio, self.inicio)

    def test_reprogramacion_no_cambia_medico_de_una_consulta_vinculada(self):
        from clinica.models import Consultation
        self.auth()
        Consultation.objects.create(appointment_id=self.cita.pk, patient_id=self.paciente.pk,
                                    doctor_id=self.usuario.pk, appointment_record=self.cita,
                                    patient_record=self.paciente, clinician_record=self.medico)
        otro = Medico.objects.create(documento='cam2', nombres='Otro médico', rol='Medico',
                                    especialidad='General', identificador_profesional='cam2')
        destino = self.inicio+timedelta(hours=1)
        Disponibilidad.objects.create(medico=otro, inicio=destino, fin=destino+timedelta(hours=1), tipo='ATENCION')
        respuesta = self.client.post(self.reprogramar, dict(self.datos, medico=otro.pk), format='json')
        self.assertEqual(respuesta.status_code, 400, respuesta.data)
        self.cita.refresh_from_db()
        self.assertEqual(self.cita.medico_id, self.medico.pk)

    def test_reprogramar_conserva_id_duracion_y_audita(self):
        self.auth()
        r = self.client.post(self.reprogramar, self.datos, format='json')
        self.assertEqual(r.status_code, 200)
        self.cita.refresh_from_db()
        self.assertEqual(self.cita.inicio, self.inicio + timedelta(hours=1))
        self.assertEqual(self.cita.fin, self.inicio + timedelta(hours=1, minutes=30))
        self.assertEqual(self.cita.duracion_minutos, 30)
        self.assertEqual(r.data['id'], self.cita.pk)
        evento = AuditEvent.objects.get(action='CITA_REPROGRAMADA')
        self.assertEqual(evento.details['motivo'], 'Cambio de horario')

    def test_fallo_reprogramacion_conserva_cita_original(self):
        self.auth()
        otro = Paciente.objects.create(tipo_documento='CEDULA', numero_documento='cam2', nombres='Otro', fecha_nacimiento=date(2000, 1, 1), contacto='')
        inicio = self.inicio + timedelta(hours=1)
        Cita.objects.create(medico=self.medico, paciente=otro, inicio=inicio, fin=inicio + timedelta(minutes=30), duracion_minutos=30, motivo='Control')
        self.assertEqual(self.client.post(self.reprogramar, self.datos, format='json').status_code, 409)
        self.cita.refresh_from_db()
        self.assertEqual(self.cita.inicio, self.inicio)
        self.assertEqual(self.cita.fin, self.inicio + timedelta(minutes=30))
        self.assertFalse(AuditEvent.objects.filter(action='CITA_REPROGRAMADA').exists())

    def test_cancelar_libera_horario_y_conserva_historial(self):
        self.auth()
        self.assertEqual(self.client.post(self.cancelar, {'motivo': 'No puede asistir'}, format='json').status_code, 200)
        self.cita.refresh_from_db()
        self.assertEqual(self.cita.estado, Cita.Estado.CANCELADA)
        self.assertEqual(self.cita.motivo_cancelacion, 'No puede asistir')
        self.assertTrue(AuditEvent.objects.filter(action='CITA_CANCELADA', entity_id=str(self.cita.pk)).exists())
        Cita.objects.create(medico=self.medico, paciente=self.paciente, inicio=self.inicio, fin=self.inicio + timedelta(minutes=30), duracion_minutos=30, motivo='Nueva')
        self.assertEqual(self.client.post(self.cancelar, {'motivo': 'Otra vez'}, format='json').status_code, 400)
        self.assertEqual(self.client.post(self.reprogramar, self.datos, format='json').status_code, 400)

    def test_permisos_estados_y_validaciones(self):
        self.assertEqual(self.client.post(self.cancelar, {'motivo': 'Prueba'}, format='json').status_code, 401)
        self.auth()
        self.usuario.profile.role = Profile.Role.CASHIER
        self.usuario.profile.save()
        self.assertEqual(self.client.post(self.reprogramar, self.datos, format='json').status_code, 403)
        self.assertEqual(self.client.post(self.cancelar, {'motivo': 'Prueba'}, format='json').status_code, 403)
        self.usuario.profile.role = Profile.Role.RECEPTION
        self.usuario.profile.save()
        self.assertEqual(self.client.post(self.cancelar, {'motivo': ' '}, format='json').status_code, 400)
        self.assertEqual(self.client.post(self.reprogramar, dict(self.datos, medico=99999), format='json').status_code, 400)
        self.cita.estado = Cita.Estado.ATENDIDA
        self.cita.save()
        self.assertEqual(self.client.post(self.cancelar, {'motivo': 'Prueba'}, format='json').status_code, 400)
        self.assertEqual(self.client.post(self.reprogramar, self.datos, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/agenda/citas/99999/cancelar/', {'motivo': 'Prueba'}, format='json').status_code, 404)

    def test_cambio_medico_y_rechazo_de_bloqueo(self):
        self.auth()
        medico = Medico.objects.create(documento='cam2', nombres='Otro médico', rol='Medico', especialidad='General', identificador_profesional='cam2')
        Disponibilidad.objects.create(medico=medico, inicio=self.inicio, fin=self.inicio + timedelta(hours=4), tipo='ATENCION')
        Disponibilidad.objects.create(medico=medico, inicio=self.inicio + timedelta(hours=1), fin=self.inicio + timedelta(hours=2), tipo='BLOQUEO')
        datos = dict(self.datos, medico=medico.pk)
        self.assertEqual(self.client.post(self.reprogramar, datos, format='json').status_code, 400)
        self.cita.refresh_from_db()
        self.assertEqual(self.cita.medico_id, self.medico.pk)
        datos['inicio'] = (self.inicio + timedelta(hours=2)).isoformat()
        self.assertEqual(self.client.post(self.reprogramar, datos, format='json').status_code, 200)
        self.cita.refresh_from_db()
        self.assertEqual(self.cita.medico_id, medico.pk)

    def test_fallo_auditoria_revierte_cancelacion(self):
        from unittest.mock import patch
        from . import services
        with patch('agenda.services.core_repo.audit', side_effect=RuntimeError('auditoría no disponible')):
            with self.assertRaises(RuntimeError):
                services.cancelar_cita(self.usuario, self.cita.pk, 'Prueba')
        self.cita.refresh_from_db()
        self.assertEqual(self.cita.estado, Cita.Estado.PENDIENTE)
        self.assertEqual(self.cita.motivo_cancelacion, '')

    def test_duracion_no_cambia_con_parametro_actual(self):
        from core.models import Parameter
        Parameter.objects.update_or_create(pk=1, defaults={'duration_minutes': 60})
        self.auth()
        self.assertEqual(self.client.post(self.reprogramar, self.datos, format='json').status_code, 200)
        self.cita.refresh_from_db()
        self.assertEqual(self.cita.fin - self.cita.inicio, timedelta(minutes=30))


class ConsultaCedulaAPITests(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user(username='paciente_rf11')
        self.paciente = Paciente.objects.create(usuario=self.usuario, tipo_documento='CEDULA', numero_documento='0102030400', nombres='Paciente', fecha_nacimiento=date(2000, 1, 1), contacto='')
        self.admin = get_user_model().objects.create_user(username='recepcion_rf11')
        Profile.objects.create(user=self.admin, role=Profile.Role.RECEPTION)
        self.sin_permiso = get_user_model().objects.create_user(username='sin_permiso_rf11')
        Profile.objects.create(user=self.sin_permiso, role=Profile.Role.CASHIER)
        self.medico = Medico.objects.create(documento='rf11', nombres='Médico', rol='Medico', especialidad='General', identificador_profesional='rf11')
        self.inicio = timezone.now().replace(microsecond=0)
        self.cita = Cita.objects.create(paciente=self.paciente, medico=self.medico, inicio=self.inicio,
                                         fin=self.inicio + timedelta(minutes=30), duracion_minutos=30, motivo='Información privada')
        self.url = '/api/v1/pacientes/0102030400/citas'
        self.client = APIClient()

    def auth(self, user):
        token = Token.objects.create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION='Token ' + token.key)

    def test_anonimo_y_permiso_previo_a_validacion(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.auth(self.sin_permiso)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.get('/api/v1/pacientes/invalida/citas').status_code, 403)

    def test_paciente_solo_su_identidad_y_sin_datos_clinicos(self):
        self.auth(self.usuario)
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(len(respuesta.data), 1)
        self.assertEqual(set(respuesta.data[0]), {'id', 'inicio', 'fin', 'medico', 'estado'})
        self.assertEqual(respuesta.data[0]['id'], self.cita.pk)
        self.assertEqual(self.client.get('/api/v1/pacientes/0102030405/citas').status_code, 403)
        self.assertEqual(self.client.get('/api/v1/pacientes/invalida/citas').status_code, 403)

    def test_recepcion_validacion_y_lista_vacia(self):
        self.auth(self.admin)
        self.assertEqual(self.client.get('/api/v1/pacientes/0102030405/citas').status_code, 400)
        self.assertEqual(self.client.get('/api/v1/pacientes/0102030401/citas').status_code, 400)
        self.cita.delete()
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data, [])

    def test_recepcion_cedula_valida_sin_paciente_devuelve_lista_vacia(self):
        self.auth(self.admin)
        respuesta = self.client.get('/api/v1/pacientes/0102030418/citas')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data, [])

    def test_paciente_no_puede_ver_cedula_valida_ajena(self):
        self.auth(self.usuario)
        self.assertEqual(self.client.get('/api/v1/pacientes/0102030418/citas').status_code, 403)

    def test_recepcion_puede_consultar_y_solo_recibe_campos_permitidos(self):
        self.auth(self.admin)
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(set(respuesta.data[0]), {'id', 'inicio', 'fin', 'medico', 'estado'})
        self.assertNotIn('Información privada', str(respuesta.data))


class CoberturaDisponibilidadAPITests(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user(username='cobertura')
        Profile.objects.create(user=self.usuario, role=Profile.Role.RECEPTION)
        token = Token.objects.create(user=self.usuario)
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION='Token ' + token.key)
        self.medico = Medico.objects.create(documento='cob1', nombres='Médico', rol='Medico', especialidad='General', identificador_profesional='cob1')
        self.paciente = Paciente.objects.create(tipo_documento='CEDULA', numero_documento='cob1', nombres='Paciente', fecha_nacimiento=date(2000, 1, 1), contacto='')
        self.inicio = timezone.now().replace(microsecond=0) + timedelta(days=1)
        self.disponibilidad = Disponibilidad.objects.create(medico=self.medico, inicio=self.inicio, fin=self.inicio + timedelta(hours=2), tipo='ATENCION')
        self.cita = Cita.objects.create(medico=self.medico, paciente=self.paciente, inicio=self.inicio + timedelta(minutes=30), fin=self.inicio + timedelta(minutes=60), duracion_minutos=30, motivo='Control')
        self.url = f'/api/agenda/disponibilidades/{self.disponibilidad.pk}/'

    def verificar_rechazo(self, respuesta):
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('citas pendientes', str(respuesta.data))
        self.disponibilidad.refresh_from_db()
        self.cita.refresh_from_db()
        self.assertEqual((self.disponibilidad.inicio, self.disponibilidad.fin, self.disponibilidad.tipo),
                         (self.inicio, self.inicio + timedelta(hours=2), 'ATENCION'))
        self.assertEqual((self.cita.inicio, self.cita.fin, self.cita.estado),
                         (self.inicio + timedelta(minutes=30), self.inicio + timedelta(minutes=60), 'PENDIENTE'))
        self.assertFalse(AuditEvent.objects.filter(entity='disponibilidad', entity_id=str(self.disponibilidad.pk)).exists())

    def test_no_elimina_unica_cobertura(self):
        self.verificar_rechazo(self.client.delete(self.url))

    def test_no_reduce_cobertura_de_cita(self):
        self.verificar_rechazo(self.client.patch(self.url, {'fin': (self.inicio + timedelta(minutes=45)).isoformat()}, format='json'))

    def test_no_desplaza_cobertura_de_cita(self):
        self.verificar_rechazo(self.client.patch(self.url, {'inicio': (self.inicio + timedelta(minutes=45)).isoformat()}, format='json'))

    def test_no_convierte_cobertura_en_bloqueo(self):
        self.verificar_rechazo(self.client.patch(self.url, {'tipo': 'BLOQUEO', 'inicio': (self.inicio + timedelta(minutes=90)).isoformat()}, format='json'))

    def test_permite_eliminar_si_hay_otra_cobertura_completa(self):
        Disponibilidad.objects.create(medico=self.medico, inicio=self.cita.inicio, fin=self.cita.fin, tipo='ATENCION')
        self.assertEqual(self.client.delete(self.url).status_code, 204)
        self.assertTrue(Cita.objects.filter(pk=self.cita.pk, estado='PENDIENTE').exists())
        self.assertTrue(AuditEvent.objects.filter(action='DISPONIBILIDAD_ELIMINADA', entity_id=str(self.disponibilidad.pk)).exists())

    def test_permite_reducir_o_cambiar_tipo_si_otra_cobertura_es_completa(self):
        Disponibilidad.objects.create(medico=self.medico, inicio=self.cita.inicio, fin=self.cita.fin, tipo='ATENCION')
        respuesta = self.client.patch(self.url, {'tipo': 'BLOQUEO', 'inicio': (self.inicio + timedelta(minutes=90)).isoformat()}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        self.cita.refresh_from_db()
        self.assertEqual(self.cita.estado, 'PENDIENTE')
        self.assertTrue(AuditEvent.objects.filter(action='DISPONIBILIDAD_ACTUALIZADA', entity_id=str(self.disponibilidad.pk)).exists())

    def test_intervalos_parciales_no_forman_cobertura(self):
        medio = self.cita.inicio + timedelta(minutes=15)
        Disponibilidad.objects.create(medico=self.medico, inicio=self.cita.inicio, fin=medio, tipo='ATENCION')
        Disponibilidad.objects.create(medico=self.medico, inicio=medio, fin=self.cita.fin, tipo='ATENCION')
        self.verificar_rechazo(self.client.delete(self.url))

    def test_cita_cancelada_no_impide_eliminacion(self):
        self.cita.estado = 'CANCELADA'
        self.cita.save(update_fields=['estado'])
        self.assertEqual(self.client.delete(self.url).status_code, 204)

    def test_conversion_a_bloqueo_que_cruza_cita_se_rechaza_aunque_haya_cobertura(self):
        Disponibilidad.objects.create(medico=self.medico, inicio=self.cita.inicio, fin=self.cita.fin, tipo='ATENCION')
        self.verificar_rechazo(self.client.patch(self.url, {'tipo': 'BLOQUEO'}, format='json'))

    def test_permite_modificacion_si_cita_sigue_cubierta(self):
        respuesta = self.client.patch(self.url, {'fin': self.cita.fin.isoformat()}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(AuditEvent.objects.filter(action='DISPONIBILIDAD_ACTUALIZADA', entity_id=str(self.disponibilidad.pk)).exists())

    def test_permite_reduccion_con_otra_cobertura_completa(self):
        Disponibilidad.objects.create(medico=self.medico, inicio=self.cita.inicio, fin=self.cita.fin, tipo='ATENCION')
        respuesta = self.client.patch(self.url, {'fin': (self.inicio + timedelta(minutes=45)).isoformat()}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        self.cita.refresh_from_db()
        self.assertEqual(self.cita.estado, 'PENDIENTE')

    def test_no_cuenta_cobertura_de_otro_medico(self):
        otro = Medico.objects.create(documento='cob2', nombres='Otro', rol='Medico', especialidad='General', identificador_profesional='cob2')
        Disponibilidad.objects.create(medico=otro, inicio=self.cita.inicio, fin=self.cita.fin, tipo='ATENCION')
        self.verificar_rechazo(self.client.delete(self.url))

    def test_convertir_bloqueo_a_atencion_es_permitido(self):
        bloqueo = Disponibilidad.objects.create(medico=self.medico, inicio=self.inicio + timedelta(hours=3), fin=self.inicio + timedelta(hours=4), tipo='BLOQUEO')
        respuesta = self.client.patch(f'/api/agenda/disponibilidades/{bloqueo.pk}/', {'tipo': 'ATENCION'}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        bloqueo.refresh_from_db()
        self.assertEqual(bloqueo.tipo, 'ATENCION')


class CoberturaSimultaneaTests(TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_reserva_y_eliminacion_no_dejan_cita_sin_cobertura(self):
        from core.models import Parameter
        self.assertEqual(connection.vendor, 'postgresql')
        usuario = get_user_model().objects.create_user(username='cob_concurrente')
        Profile.objects.create(user=usuario, role=Profile.Role.RECEPTION)
        token = Token.objects.create(user=usuario).key
        medico = Medico.objects.create(documento='cc1', nombres='Médico', rol='Medico', especialidad='General', identificador_profesional='cc1')
        paciente = Paciente.objects.create(tipo_documento='CEDULA', numero_documento='cc1', nombres='Paciente', fecha_nacimiento=date(2000, 1, 1), contacto='')
        inicio = timezone.now().replace(microsecond=0) + timedelta(days=1)
        disponibilidad = Disponibilidad.objects.create(medico=medico, inicio=inicio, fin=inicio + timedelta(hours=1), tipo='ATENCION')
        Parameter.objects.create(pk=1, duration_minutes=30)
        barrera = Barrier(2, timeout=10)

        def operacion(tipo):
            close_old_connections()
            try:
                cliente = APIClient()
                cliente.credentials(HTTP_AUTHORIZATION='Token ' + token)
                barrera.wait()
                if tipo == 'reserva':
                    return cliente.post('/api/agenda/citas/', {'medico': medico.pk, 'paciente': paciente.pk, 'inicio': inicio.isoformat(), 'motivo': 'Control'}, format='json').status_code
                return cliente.delete(f'/api/agenda/disponibilidades/{disponibilidad.pk}/').status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            reserva, eliminacion = list(executor.map(operacion, ['reserva', 'eliminar']))
        self.assertIn((reserva, eliminacion), [(201, 400), (400, 204)])
        if reserva == 201:
            self.assertTrue(Disponibilidad.objects.filter(pk=disponibilidad.pk).exists())
            self.assertEqual(Cita.objects.filter(estado='PENDIENTE').count(), 1)
        else:
            self.assertFalse(Cita.objects.exists())


class CedulaExteriorTemporalTests(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user(username='exterior_recepcion')
        Profile.objects.create(user=self.usuario, role=Profile.Role.RECEPTION)
        self.client = APIClient()
        self.client.force_authenticate(user=self.usuario)
        self.url = '/api/v1/pacientes/3000000004/citas'

    def test_cedula_exterior_valida_recepcion(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data, [])

    def test_paciente_vinculado_y_control_identidad(self):
        usuario = get_user_model().objects.create_user(username='exterior_paciente')
        Paciente.objects.create(usuario=usuario, tipo_documento='CEDULA', numero_documento='3000000004', nombres='Paciente ficticio', fecha_nacimiento=date(2000, 1, 1), contacto='')
        self.client.force_authenticate(user=usuario)
        self.assertEqual(self.client.get(self.url).status_code, 200)
        self.assertEqual(self.client.get('/api/v1/pacientes/0102030400/citas').status_code, 403)

    def test_rechaza_cedula_exterior_con_digito_invalido(self):
        self.assertEqual(self.client.get('/api/v1/pacientes/3000000005/citas').status_code, 400)
        self.assertEqual(self.client.get('/api/v1/pacientes/3060000004/citas').status_code, 400)
        self.assertEqual(self.client.get('/api/v1/pacientes/300000004/citas').status_code, 400)


class CedulaExteriorValidadorTests(SimpleTestCase):
    def test_reutiliza_validador_compartido_si_ya_acepta_el_prefijo(self):
        from unittest.mock import patch
        from .services import consultar_por_cedula
        with (
            patch('registros.validadores.cedula_valida', return_value=True) as validar,
            patch('agenda.repositories.citas_por_cedula', return_value=[]) as consultar,
        ):
            self.assertEqual(consultar_por_cedula('3000000004'), [])
            validar.assert_called_once_with('3000000004')
            consultar.assert_called_once_with('3000000004')

    def test_valores_invalidos_no_producen_error(self):
        from registros.validadores import cedula_valida
        for valor in (None, '', '300000000', '30000000044', '３０00000004', '3000000005', '3060000004', '3100000004'):
            with self.subTest(valor=valor):
                self.assertFalse(cedula_valida(valor))
