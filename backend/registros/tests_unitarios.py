"""Pruebas unitarias de registros (T02.04): sin base de datos, con repositorio y auditoría simulados."""
import doctest
from contextlib import nullcontext
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.db import IntegrityError
from django.test import SimpleTestCase
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.test import APIRequestFactory, force_authenticate

from registros import services, validadores
from registros.models import Colaborador, Medico, Paciente
from registros.validadores import cedula_valida
from registros.views import MedicoDetalle

HOY = date(2026, 7, 15)
ACTOR = SimpleNamespace(pk=1)

# Las funciones con @transaction.atomic se prueban sin el decorador para no abrir la base.
guardar_paciente = services.guardar_paciente.__wrapped__
medico_activo = services.medico_activo.__wrapped__


def load_tests(loader, tests, pattern):
    """Suma los doctest de validadores.py a la ejecución de unittest."""
    tests.addTests(doctest.DocTestSuite(validadores))
    return tests


def error_integridad(restriccion=None, columna=None):
    """IntegrityError como el de PostgreSQL: el diagnóstico va en __cause__.diag."""
    causa = Exception('error del controlador')
    causa.diag = SimpleNamespace(constraint_name=restriccion, column_name=columna)
    error = IntegrityError('conflicto')
    error.__cause__ = causa
    return error


class ServicioBase(SimpleTestCase):
    """Reemplaza el repositorio, la auditoría y la transacción interna de _guardar."""

    def setUp(self):
        self.repo = self.simular('registros.services.repo')
        # Clases reales: los servicios capturan Modelo.DoesNotExist y crean instancias.
        self.repo.Paciente = Paciente
        self.repo.Colaborador = Colaborador
        self.repo.Medico = Medico
        self.audit = self.simular('registros.services.core_repo.audit')
        self.simular('registros.services.transaction').atomic.side_effect = nullcontext

    def simular(self, ruta, **opciones):
        parche = patch(ruta, **opciones)
        self.addCleanup(parche.stop)
        return parche.start()

    def assertErrorValidacion(self, error, esperado):
        """Compara campos y mensajes completos, no solo la presencia del campo."""
        self.assertEqual({campo: str(detalle) for campo, detalle in error.detail.items()}, esperado)


class CedulaValidaUnitariaTests(SimpleTestCase):
    def test_valida(self):
        self.assertIs(cedula_valida('0102030400'), True)

    def test_prefijo_30_exterior(self):
        self.assertIs(cedula_valida('3000000004'), True)

    def test_nueve_digitos(self):
        self.assertIs(cedula_valida('010203040'), False)

    def test_provincia_25_con_verificador_correcto(self):
        self.assertIs(cedula_valida('2500000001'), False)

    def test_tercer_digito_6_con_verificador_correcto(self):
        self.assertIs(cedula_valida('0160000006'), False)

    def test_digito_verificador_incorrecto(self):
        self.assertIs(cedula_valida('0102030405'), False)

    def test_letras(self):
        for numero in ['01020304AB', 'ABCDEFGHIJ']:
            with self.subTest(numero=numero):
                self.assertIs(cedula_valida(numero), False)

    def test_cadena_vacia(self):
        self.assertIs(cedula_valida(''), False)


class ErrorIntegridadTests(ServicioBase):
    def assertTraduce(self, original, esperado):
        error = services._error(original)
        self.assertIsInstance(error, ValidationError)
        self.assertErrorValidacion(error, esperado)

    def test_restricciones_unicas(self):
        # Escritas aquí, no leídas de UNICOS, para detectar cambios de campo o de mensaje.
        esperados = {
            'paciente_documento_unico':
                {'numero_documento': 'Ya existe un paciente con ese tipo y número de documento.'},
            'registros_paciente_usuario_id_key':
                {'usuario_id': 'El usuario ya está vinculado a otro paciente.'},
            'receptor_paciente_identificacion_unico':
                {'identificacion': 'El paciente ya tiene un receptor con esa identificación.'},
            'registros_colaborador_documento_key':
                {'documento': 'Ya existe un colaborador con ese documento.'},
            'registros_colaborador_usuario_id_key':
                {'usuario_id': 'El usuario ya está vinculado a otro colaborador.'},
            'registros_medico_identificador_profesional_key':
                {'identificador_profesional': 'Ya existe un médico con ese identificador profesional.'},
        }
        self.assertEqual(set(services.UNICOS), set(esperados))
        for restriccion, esperado in esperados.items():
            with self.subTest(restriccion=restriccion):
                self.assertTraduce(error_integridad(restriccion), esperado)

    def test_no_vacio_deduce_el_campo(self):
        for restriccion, campo in [('paciente_nombres_no_vacio', 'nombres'),
                                   ('medico_identificador_profesional_no_vacio', 'identificador_profesional')]:
            with self.subTest(restriccion=restriccion):
                self.assertTraduce(error_integridad(restriccion), {campo: 'Campo obligatorio.'})

    def test_columna_sin_restriccion(self):
        self.assertTraduce(error_integridad(columna='contacto'), {'contacto': 'Campo obligatorio.'})

    def test_restriccion_desconocida(self):
        self.assertTraduce(error_integridad('otra_restriccion'), {'detail': 'Datos en conflicto.'})


class GuardarPacienteTests(ServicioBase):
    def setUp(self):
        super().setUp()
        self.simular('registros.services.timezone.localdate', return_value=HOY)
        self.paciente = Paciente(pk=7, tipo_documento='CEDULA', numero_documento='0102030400',
                                 nombres='Paciente Ficticio', fecha_nacimiento=date(1990, 1, 1),
                                 contacto='099000000')
        self.repo.locked_paciente.return_value = self.paciente
        self.save = self.simular('registros.models.Paciente.save', autospec=True)

    def test_fecha_futura_no_bloquea_ni_audita(self):
        with self.assertRaises(ValidationError) as error:
            guardar_paciente(ACTOR, {'fecha_nacimiento': HOY + timedelta(days=1)}, 7)
        self.assertErrorValidacion(error.exception, {'fecha_nacimiento': 'No puede ser una fecha futura.'})
        self.repo.locked_paciente.assert_not_called()
        self.save.assert_not_called()
        self.audit.assert_not_called()

    def test_fecha_de_hoy_se_acepta(self):
        resultado = guardar_paciente(ACTOR, {'fecha_nacimiento': HOY}, 7)
        self.assertEqual(resultado.fecha_nacimiento, HOY)
        self.save.assert_called_once_with(self.paciente)
        # Las fechas se auditan en formato ISO porque details es JSON.
        self.audit.assert_called_once_with(ACTOR, 'PACIENTE_ACTUALIZADO', 'paciente', 7, {
            'cambios': {'fecha_nacimiento': {'anterior': '1990-01-01', 'nuevo': '2026-07-15'}}})

    def test_sin_cambios_no_guarda_ni_audita(self):
        resultado = guardar_paciente(ACTOR, {'nombres': 'Paciente Ficticio'}, 7)
        self.assertIs(resultado, self.paciente)
        self.repo.locked_paciente.assert_called_once_with(7)
        self.save.assert_not_called()
        self.audit.assert_not_called()

    def test_con_cambios_guarda_y_audita_solo_lo_modificado(self):
        resultado = guardar_paciente(
            ACTOR, {'nombres': 'Paciente Corregido', 'contacto': '099000000'}, 7)
        self.assertIs(resultado, self.paciente)
        self.assertEqual(resultado.nombres, 'Paciente Corregido')
        self.repo.locked_paciente.assert_called_once_with(7)
        self.save.assert_called_once_with(self.paciente)
        self.audit.assert_called_once_with(ACTOR, 'PACIENTE_ACTUALIZADO', 'paciente', 7, {
            'cambios': {'nombres': {'anterior': 'Paciente Ficticio', 'nuevo': 'Paciente Corregido'}}})

    def test_alta_audita_los_campos_sin_sus_valores(self):
        def insertar(paciente):
            paciente.pk = 12  # La base asigna el pk al insertar.

        self.save.side_effect = insertar
        resultado = guardar_paciente(ACTOR, {'nombres': 'Paciente Nuevo', 'contacto': '099000001'})
        self.assertEqual((resultado.nombres, resultado.contacto), ('Paciente Nuevo', '099000001'))
        self.repo.locked_paciente.assert_not_called()
        self.save.assert_called_once_with(resultado)
        self.audit.assert_called_once_with(
            ACTOR, 'PACIENTE_CREADO', 'paciente', 12, {'campos': ['contacto', 'nombres']})

    def test_error_de_integridad_se_traduce_y_no_audita(self):
        self.save.side_effect = error_integridad('paciente_documento_unico')
        with self.assertRaises(ValidationError) as error:
            guardar_paciente(ACTOR, {'numero_documento': '3000000004'}, 7)
        self.assertErrorValidacion(error.exception, {
            'numero_documento': 'Ya existe un paciente con ese tipo y número de documento.'})
        self.save.assert_called_once_with(self.paciente)
        self.audit.assert_not_called()


class ColaboradorTests(ServicioBase):
    def test_bloqueado_rechaza_a_un_medico(self):
        self.repo.es_medico.return_value = True
        with self.assertRaises(ValidationError) as error:
            services._colaborador_bloqueado(5)
        self.assertErrorValidacion(error.exception, {
            'detail': 'Es un médico: use las operaciones de médicos.'})
        self.repo.locked_colaborador.assert_called_once_with(5)
        self.repo.es_medico.assert_called_once_with(5)

    def test_bloqueado_inexistente(self):
        self.repo.locked_colaborador.side_effect = Colaborador.DoesNotExist
        with self.assertRaises(NotFound) as error:
            services._colaborador_bloqueado(5)
        self.assertEqual(str(error.exception.detail), 'Colaborador inexistente.')
        self.repo.locked_colaborador.assert_called_once_with(5)
        self.repo.es_medico.assert_not_called()

    def test_bloqueado_devuelve_al_que_no_es_medico(self):
        self.repo.es_medico.return_value = False
        self.assertIs(services._colaborador_bloqueado(5), self.repo.locked_colaborador.return_value)
        self.repo.locked_colaborador.assert_called_once_with(5)

    def test_obtener_encontrado(self):
        self.assertIs(services.obtener_colaborador(5), self.repo.colaborador_by_id.return_value)
        self.repo.colaborador_by_id.assert_called_once_with(5)

    def test_obtener_inexistente(self):
        self.repo.colaborador_by_id.side_effect = Colaborador.DoesNotExist
        with self.assertRaises(NotFound) as error:
            services.obtener_colaborador(5)
        self.assertEqual(str(error.exception.detail), 'Colaborador inexistente.')
        self.repo.colaborador_by_id.assert_called_once_with(5)


class MedicoActivoTests(ServicioBase):
    def test_activo_se_devuelve(self):
        medico = Medico(pk=9, activo=True)
        self.repo.locked_medico.return_value = medico
        self.assertIs(medico_activo(9), medico)
        self.repo.locked_medico.assert_called_once_with(9)

    def test_inactivo(self):
        self.repo.locked_medico.return_value = Medico(pk=9, activo=False)
        with self.assertRaises(ValidationError) as error:
            medico_activo(9)
        self.assertErrorValidacion(error.exception, {
            'medico': 'El médico está inactivo y no puede recibir nuevas citas.'})
        self.repo.locked_medico.assert_called_once_with(9)

    def test_inexistente(self):
        self.repo.locked_medico.side_effect = Medico.DoesNotExist
        with self.assertRaises(ValidationError) as error:
            medico_activo(9)
        self.assertErrorValidacion(error.exception, {'medico': 'Médico inexistente.'})
        self.repo.locked_medico.assert_called_once_with(9)


@patch('registros.views.services.guardar_medico')
class MedicoDetallePatchTests(SimpleTestCase):
    def enviar(self, rol):
        usuario = SimpleNamespace(is_authenticated=True, is_active=True, is_superuser=False,
                                  profile=SimpleNamespace(role=rol))
        request = APIRequestFactory().patch('/api/medicos/9/', {'nombres': 'Médico Corregido'}, format='json')
        force_authenticate(request, usuario)
        return usuario, MedicoDetalle.as_view()(request, pk=9)

    def test_admin_actualiza_solo_lo_enviado(self, guardar_medico):
        guardar_medico.return_value = Medico(
            pk=9, id=9, documento='1100000001', nombres='Médico Corregido', rol='Médico',
            especialidad='Medicina general', identificador_profesional='MSP-0001')
        usuario, response = self.enviar('ADMIN')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {
            'id': 9, 'usuario_id': None, 'documento': '1100000001', 'nombres': 'Médico Corregido',
            'rol': 'Médico', 'activo': True, 'especialidad': 'Medicina general',
            'identificador_profesional': 'MSP-0001'})
        # Validación parcial: no exige los demás campos ni agrega el rol por defecto.
        guardar_medico.assert_called_once_with(usuario, {'nombres': 'Médico Corregido'}, 9)

    def test_recepcion_no_puede_actualizar(self, guardar_medico):
        _, response = self.enviar('RECEPTION')
        self.assertEqual(response.status_code, 403)
        guardar_medico.assert_not_called()
