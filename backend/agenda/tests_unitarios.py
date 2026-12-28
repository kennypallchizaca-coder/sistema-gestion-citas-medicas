"""Pruebas unitarias de Agenda para T02.04.

Sin horario general definido, la validación acepta el intervalo:

>>> from datetime import datetime, timezone
>>> from types import SimpleNamespace
>>> from agenda.services import _validar_horario_general
>>> parametro = SimpleNamespace(opening_time=None)
>>> inicio = datetime(2027, 1, 15, 14, 0, tzinfo=timezone.utc)
>>> fin = datetime(2027, 1, 15, 14, 30, tzinfo=timezone.utc)
>>> _validar_horario_general(parametro, inicio, fin) is None
True
"""

import doctest
from contextlib import ExitStack, nullcontext
from datetime import datetime, time, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.db import IntegrityError
from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError

from agenda import services
from agenda.models import Cita, Disponibilidad


INICIO = datetime(2027, 1, 15, 14, 0, tzinfo=timezone.utc)
FIN = INICIO + timedelta(minutes=30)


def load_tests(loader, tests, pattern):
    """Añade el ejemplo del módulo al descubrimiento de Django."""
    tests.addTests(doctest.DocTestSuite())
    return tests


class DisponibilidadUnitariaTests(SimpleTestCase):
    def setUp(self):
        self.medico = SimpleNamespace(pk=7)

    def test_rechaza_fin_igual_al_inicio_sin_consultar_citas(self):
        with patch('agenda.services.repo.citas_pendientes_solapadas') as pendientes:
            with self.assertRaises(ValidationError) as error:
                services._validar(INICIO, INICIO, Disponibilidad.Tipo.BLOQUEO, self.medico)
        self.assertIn('fin', error.exception.detail)
        pendientes.assert_not_called()

    def test_rechaza_fin_anterior_al_inicio(self):
        with self.assertRaises(ValidationError) as error:
            services._validar(FIN, INICIO, Disponibilidad.Tipo.ATENCION, self.medico)
        self.assertIn('fin', error.exception.detail)

    def test_rechaza_bloqueo_que_cruza_cita_pendiente(self):
        with patch('agenda.services.repo.citas_pendientes_solapadas', return_value=True) as pendientes:
            with self.assertRaises(ValidationError) as error:
                services._validar(INICIO, FIN, Disponibilidad.Tipo.BLOQUEO, self.medico)
        self.assertIn('citas pendientes', str(error.exception.detail))
        pendientes.assert_called_once_with(7, INICIO, FIN)

    def test_acepta_bloqueo_sin_citas_pendientes(self):
        with patch('agenda.services.repo.citas_pendientes_solapadas', return_value=False):
            self.assertIsNone(services._validar(INICIO, FIN, Disponibilidad.Tipo.BLOQUEO, self.medico))

    def test_rechaza_reduccion_que_deja_cita_sin_cobertura(self):
        horario = SimpleNamespace(tipo=Disponibilidad.Tipo.ATENCION, medico_id=7, pk=8,
                                  inicio=INICIO, fin=FIN + timedelta(hours=1))
        with patch('agenda.services.repo.citas_cubiertas_sin_otra_disponibilidad',
                   return_value=[(INICIO, FIN)]) as citas:
            with self.assertRaises(ValidationError) as error:
                services._validar_cobertura_citas(horario, INICIO, FIN - timedelta(minutes=1),
                                                  Disponibilidad.Tipo.ATENCION)
        self.assertIn('sin cobertura', str(error.exception.detail))
        citas.assert_called_once_with(7, 8, horario.inicio, horario.fin)

    def test_acepta_cambio_si_no_quedan_citas_sin_otra_cobertura(self):
        horario = SimpleNamespace(tipo=Disponibilidad.Tipo.ATENCION, medico_id=7, pk=8,
                                  inicio=INICIO, fin=FIN)
        with patch('agenda.services.repo.citas_cubiertas_sin_otra_disponibilidad', return_value=[]):
            self.assertIsNone(services._validar_cobertura_citas(horario))


class HorarioGeneralUnitariaTests(SimpleTestCase):
    def setUp(self):
        self.parametro = SimpleNamespace(opening_time=time(9), closing_time=time(17),
                                         timezone_name='America/Guayaquil')

    def test_acepta_horario_sin_restriccion_general(self):
        self.parametro.opening_time = None
        self.assertIsNone(services._validar_horario_general(self.parametro, INICIO, FIN))

    def test_acepta_cita_en_limites_del_horario(self):
        self.assertIsNone(services._validar_horario_general(
            self.parametro, INICIO, INICIO + timedelta(hours=8)))

    def test_rechaza_cita_antes_de_apertura(self):
        with self.assertRaises(ValidationError) as error:
            services._validar_horario_general(self.parametro, INICIO - timedelta(minutes=1), FIN)
        self.assertIn('inicio', error.exception.detail)

    def test_rechaza_cita_despues_del_cierre(self):
        with self.assertRaises(ValidationError):
            services._validar_horario_general(self.parametro, INICIO, INICIO + timedelta(hours=8, minutes=1))

    def test_rechaza_intervalo_que_cruza_de_dia(self):
        with self.assertRaises(ValidationError):
            services._validar_horario_general(self.parametro, INICIO, INICIO + timedelta(days=1))


class ReservaUnitariaTests(SimpleTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch('agenda.services.transaction.atomic', side_effect=nullcontext))
        self.medico = SimpleNamespace(pk=7)
        self.paciente = SimpleNamespace(pk=4)
        self.stack.enter_context(patch('registros.services.medico_activo', return_value=self.medico))
        self.buscar_paciente = self.stack.enter_context(
            patch('agenda.services.repo.paciente_por_id', return_value=self.paciente))
        self.stack.enter_context(patch('agenda.services.core_repo.lock_parameter',
            return_value=SimpleNamespace(duration_minutes=30, opening_time=None)))
        self.cubre = self.stack.enter_context(patch('agenda.services.repo.cubre_atencion', return_value=True))
        self.bloqueo = self.stack.enter_context(patch('agenda.services.repo.existe_bloqueo', return_value=False))
        self.crear = self.stack.enter_context(patch('agenda.services.repo.crear_cita', return_value=SimpleNamespace(pk=12)))
        self.auditar = self.stack.enter_context(patch('agenda.services.core_repo.audit'))
        self.actor = object()
        self.datos = {'medico': 7, 'paciente': 4, 'inicio': INICIO, 'motivo': 'Control'}

    def test_rechaza_paciente_inexistente_sin_crear_cita(self):
        self.buscar_paciente.return_value = None
        with self.assertRaises(ValidationError) as error:
            services.reservar_cita(self.actor, self.datos)
        self.assertIn('paciente', error.exception.detail)
        self.crear.assert_not_called()
        self.auditar.assert_not_called()

    def test_rechaza_horario_sin_atencion(self):
        self.cubre.return_value = False
        with self.assertRaises(ValidationError) as error:
            services.reservar_cita(self.actor, self.datos)
        self.assertIn('atención', str(error.exception.detail))
        self.crear.assert_not_called()
        self.auditar.assert_not_called()

    def test_rechaza_intervalo_con_bloqueo(self):
        self.bloqueo.return_value = True
        with self.assertRaises(ValidationError) as error:
            services.reservar_cita(self.actor, self.datos)
        self.assertIn('bloqueo', str(error.exception.detail))
        self.crear.assert_not_called()
        self.auditar.assert_not_called()

    def test_traduce_restricciones_de_solapamiento_a_conflicto(self):
        for nombre in ('cita_medico_sin_solapamiento', 'cita_paciente_sin_solapamiento'):
            with self.subTest(restriccion=nombre):
                causa = Exception('restricción')
                causa.diag = SimpleNamespace(constraint_name=nombre)
                integridad = IntegrityError('conflicto')
                integridad.__cause__ = causa
                self.crear.side_effect = integridad
                with self.assertRaises(services.ConflictoCita):
                    services.reservar_cita(self.actor, self.datos)
                self.auditar.assert_not_called()

    def test_no_oculta_otros_errores_de_integridad(self):
        causa = Exception('otra restricción')
        causa.diag = SimpleNamespace(constraint_name='otra_restriccion')
        integridad = IntegrityError('otro error')
        integridad.__cause__ = causa
        self.crear.side_effect = integridad
        with self.assertRaises(IntegrityError):
            services.reservar_cita(self.actor, self.datos)
        self.auditar.assert_not_called()

    def test_reserva_y_audita_una_cita_valida(self):
        resultado = services.reservar_cita(self.actor, self.datos)
        self.assertEqual(resultado.pk, 12)
        self.crear.assert_called_once_with(paciente=self.paciente, medico=self.medico, inicio=INICIO,
            fin=FIN, duracion_minutos=30, motivo='Control')
        self.assertEqual(self.auditar.call_args.args[:4], (self.actor, 'CITA_CREADA', 'cita', 12))


class CambiosDeCitaUnitariaTests(SimpleTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch('agenda.services.transaction.atomic', side_effect=nullcontext))
        self.cita = SimpleNamespace(pk=5, medico_id=7, estado=Cita.Estado.PENDIENTE,
                                    duracion_minutos=30, inicio=INICIO, fin=FIN, save=Mock())
        self.destino = SimpleNamespace(pk=9, activo=True)
        self.bloquear = self.stack.enter_context(patch('agenda.services._bloquear_cita_y_medicos',
            return_value=(self.cita, {9: self.destino})))
        self.consulta = self.stack.enter_context(patch('agenda.services.repo.cita_tiene_consulta', return_value=False))
        self.auditar = self.stack.enter_context(patch('agenda.services.core_repo.audit'))
        self.datos = {'medico': 9, 'inicio': FIN, 'motivo': 'Cambio'}

    def test_reprogramacion_rechaza_medico_inactivo(self):
        self.destino.activo = False
        with self.assertRaises(ValidationError) as error:
            services.reprogramar_cita(object(), 5, self.datos)
        self.assertIn('inactivo', str(error.exception.detail))
        self.cita.save.assert_not_called()
        self.auditar.assert_not_called()

    def test_reprogramacion_rechaza_otro_medico_si_consulta_iniciada(self):
        self.consulta.return_value = True
        with self.assertRaises(ValidationError) as error:
            services.reprogramar_cita(object(), 5, self.datos)
        self.assertIn('consulta iniciada', str(error.exception.detail))
        self.cita.save.assert_not_called()
        self.auditar.assert_not_called()

    def test_reprogramacion_rechaza_cita_no_pendiente(self):
        self.bloquear.side_effect = ValidationError({'detail': 'Solo se pueden modificar citas pendientes.'})
        with self.assertRaises(ValidationError):
            services.reprogramar_cita(object(), 5, self.datos)
        self.cita.save.assert_not_called()
        self.auditar.assert_not_called()

    def test_cancelacion_rechaza_cita_no_pendiente(self):
        self.bloquear.side_effect = ValidationError({'detail': 'Solo se pueden modificar citas pendientes.'})
        with self.assertRaises(ValidationError):
            services.cancelar_cita(object(), 5, 'Cambio de planes')
        self.cita.save.assert_not_called()
        self.auditar.assert_not_called()

    def test_cancelacion_conserva_cita_y_audita_motivo(self):
        actor = object()
        resultado = services.cancelar_cita(actor, 5, 'Cambio de planes')
        self.assertIs(resultado, self.cita)
        self.assertEqual(resultado.estado, Cita.Estado.CANCELADA)
        self.assertEqual(resultado.motivo_cancelacion, 'Cambio de planes')
        self.cita.save.assert_called_once_with(update_fields=['estado', 'motivo_cancelacion'])
        self.assertEqual(self.auditar.call_args.args[:4], (actor, 'CITA_CANCELADA', 'cita', 5))


class EstadoCitaUnitariaTests(SimpleTestCase):
    def test_bloqueo_rechaza_citas_atendidas_y_canceladas(self):
        medico = SimpleNamespace(pk=7)
        for estado in (Cita.Estado.ATENDIDA, Cita.Estado.CANCELADA):
            with self.subTest(estado=estado):
                cita = SimpleNamespace(pk=5, medico_id=7, estado=estado)
                with patch('agenda.services.repo.medico_de_cita', return_value=7), \
                     patch('agenda.services._medico_bloqueado', return_value=medico), \
                     patch('agenda.services.repo.cita_bloqueada', return_value=cita):
                    with self.assertRaises(ValidationError) as error:
                        services._bloquear_cita_y_medicos(5)
                self.assertIn('pendientes', str(error.exception.detail))


class ConsultaCedulaUnitariaTests(SimpleTestCase):
    def test_rechaza_cedula_invalida_sin_consultar_repositorio(self):
        with patch('agenda.services.repo.citas_por_cedula') as buscar:
            with self.assertRaises(ValidationError) as error:
                services.consultar_por_cedula('123')
        self.assertIn('cedula', error.exception.detail)
        buscar.assert_not_called()

    def test_devuelve_las_citas_para_cedula_valida(self):
        citas = [SimpleNamespace(pk=42)]
        with patch('agenda.services.repo.citas_por_cedula', return_value=citas) as buscar:
            resultado = services.consultar_por_cedula('3000000004')
        self.assertEqual(resultado, citas)
        buscar.assert_called_once_with('3000000004')
