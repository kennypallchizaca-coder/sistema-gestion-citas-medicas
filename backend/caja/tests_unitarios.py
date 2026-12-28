"""Pruebas unitarias de caja: sin base de datos, con las dependencias sustituidas por mocks."""
import doctest
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase
from rest_framework.exceptions import NotFound, ValidationError

from caja import services
from caja.models import Comprobante, TipoOperacion

D = Decimal


def load_tests(loader, tests, pattern):
    """Suma los doctest de services.py a la ejecución de unittest."""
    tests.addTests(doctest.DocTestSuite(services))
    return tests


def datos(**cambios):
    return {'paciente_id': 1, 'receptor_id': 2, 'forma_pago': 'EFECTIVO',
            'detalles': [{'concepto': 'CONSULTA', 'cantidad': 1,
                          'precio_unitario': D('20'), 'valor': D('20')}], **cambios}


class HuellaTests(SimpleTestCase):
    def test_no_depende_de_los_decimales_escritos(self):
        otra = datos()
        otra['detalles'][0]['valor'] = D('20.00')
        self.assertEqual(services._huella(datos(), TipoOperacion.INGRESO),
                         services._huella(otra, TipoOperacion.INGRESO))

    def test_cambia_si_cambia_la_forma_de_pago(self):
        self.assertNotEqual(services._huella(datos(), TipoOperacion.INGRESO),
                            services._huella(datos(forma_pago='TARJETA'), TipoOperacion.INGRESO))

    def test_distingue_cantidad_aunque_el_importe_sea_igual(self):
        dos_por_diez = datos()
        dos_por_diez['detalles'][0].update(cantidad=2, precio_unitario=D('10'))
        self.assertNotEqual(services._huella(datos(), TipoOperacion.INGRESO),
                            services._huella(dos_por_diez, TipoOperacion.INGRESO))

    def test_misma_clave_con_otros_datos_es_conflicto(self):
        with self.assertRaises(services.Conflicto):
            services._repetido(SimpleNamespace(huella='a'), 'b')

    def test_misma_clave_con_mismos_datos_no_crea_otro(self):
        previo = SimpleNamespace(huella='a')
        self.assertEqual(services._repetido(previo, 'a'), (previo, False))


@patch('caja.services.repo.crear_asiento')
@patch('caja.services.repo.crear_movimiento')
class RegistrarTests(SimpleTestCase):
    comprobante = SimpleNamespace(total=D('35.00'), forma_pago='EFECTIVO')

    def lineas(self, debe, haber):
        return [{'debe': D(debe), 'haber': D('0')}, {'debe': D('0'), 'haber': D(haber)}]

    def test_asiento_descuadrado_no_escribe_nada(self, movimiento, asiento):
        with self.assertRaises(ValidationError):
            services._registrar('u', self.comprobante, 'INGRESO', 'f', 'g', self.lineas('35', '34.99'))
        movimiento.assert_not_called()
        asiento.assert_not_called()

    def test_cuadrado_pero_distinto_del_total_se_rechaza(self, movimiento, asiento):
        with self.assertRaises(ValidationError):
            services._registrar('u', self.comprobante, 'INGRESO', 'f', 'g', self.lineas('30', '30'))
        movimiento.assert_not_called()

    def test_asiento_cuadrado_registra_movimiento_y_asiento(self, movimiento, asiento):
        lineas = self.lineas('35', '35')
        services._registrar('u', self.comprobante, 'INGRESO', 'hoy', 'glosa', lineas)
        movimiento.assert_called_once_with(
            comprobante=self.comprobante, tipo='INGRESO', forma_pago='EFECTIVO',
            valor=D('35.00'), fecha='hoy', creado_por='u')
        asiento.assert_called_once_with(
            lineas, movimiento=movimiento.return_value, fecha='hoy', glosa='glosa', original=None)


# __wrapped__ ejecuta la función sin transaction.atomic, que exigiría una base de datos.
@patch('caja.services._registrar')
@patch('caja.services._bloqueado')
class TransicionesDeEstadoTests(SimpleTestCase):
    def test_reversar_un_borrador_es_conflicto(self, bloqueado, registrar):
        bloqueado.return_value = SimpleNamespace(estado=Comprobante.Estado.BORRADOR)
        with self.assertRaisesMessage(services.Conflicto, 'confirmado'):
            services.reversar_comprobante.__wrapped__('u', 1, 'motivo')
        registrar.assert_not_called()

    def test_reversar_un_anulado_es_conflicto(self, bloqueado, registrar):
        bloqueado.return_value = SimpleNamespace(estado=Comprobante.Estado.ANULADO)
        with self.assertRaisesMessage(services.Conflicto, 'ya fue reversado'):
            services.reversar_comprobante.__wrapped__('u', 1, 'motivo')
        registrar.assert_not_called()

    def test_confirmar_un_anulado_es_conflicto(self, bloqueado, registrar):
        bloqueado.return_value = SimpleNamespace(estado=Comprobante.Estado.ANULADO)
        with self.assertRaises(services.Conflicto):
            services.confirmar_comprobante.__wrapped__('u', 1)
        registrar.assert_not_called()

    def test_confirmar_dos_veces_no_vuelve_a_registrar(self, bloqueado, registrar):
        bloqueado.return_value = SimpleNamespace(estado=Comprobante.Estado.CONFIRMADO)
        with patch('caja.services.obtener_comprobante', return_value='mismo'):
            self.assertEqual(services.confirmar_comprobante.__wrapped__('u', 1), 'mismo')
        registrar.assert_not_called()


class ReportesTests(SimpleTestCase):
    @patch('caja.services.core_repo.parameter', return_value=SimpleNamespace(currency='USD'))
    @patch('caja.services.listar_movimientos')
    @patch('caja.services.repo.totales_por_forma_pago')
    def test_resumen_resta_reversos_y_egresos(self, totales, _listar, _parametros):
        totales.return_value = [
            {'ingresos': D('60.50'), 'reversos': D('35'), 'egresos': D('10'), 'reversos_egresos': D('4')}]
        resultado = services.resumen({})
        self.assertEqual(resultado['neto'], D('19.50'))
        self.assertEqual(resultado['por_forma_pago'][0]['neto'], D('19.50'))

    @patch('caja.services.core_repo.parameter',
           return_value=SimpleNamespace(currency='USD', timezone_name='America/Guayaquil'))
    @patch('caja.services.listar_comprobantes')
    def test_total_neto_excluye_borradores_y_anulados(self, listar, _parametros):
        listar.return_value = [
            SimpleNamespace(estado=estado, total=D(total)) for estado, total in
            [(Comprobante.Estado.CONFIRMADO, '10'), (Comprobante.Estado.ANULADO, '7'),
             (Comprobante.Estado.BORRADOR, '100')]]
        r = services.reporte_comprobantes({})
        self.assertEqual((r['total_emitido'], r['total_anulado'], r['total_neto']),
                         (D('17'), D('7'), D('10')))

    @patch('caja.services.core_repo.audit')
    def test_auditoria_de_exportacion_no_guarda_el_paciente(self, audit):
        services.auditar_exportacion_comprobantes('u', {'paciente_id': 99, 'estado': 'ANULADO'}, 3)
        detalle = audit.call_args.args[-1]
        self.assertEqual(detalle, {'filtros': {'estado': 'ANULADO', 'por_paciente': True}, 'cantidad': 3})


class ErroresDeBusquedaTests(SimpleTestCase):
    @patch('caja.services.repo.cuenta_by_id')
    def test_cuenta_inexistente(self, buscar):
        buscar.side_effect = services.repo.CuentaContable.DoesNotExist
        with self.assertRaisesMessage(NotFound, 'Cuenta inexistente'):
            services.obtener_cuenta(5)

    @patch('caja.services.repo.comprobante_by_id')
    def test_un_egreso_no_se_consulta_como_ingreso(self, buscar):
        buscar.return_value = MagicMock(tipo=TipoOperacion.EGRESO)
        with self.assertRaises(NotFound):
            services.obtener_comprobante(1, TipoOperacion.INGRESO)


@patch('caja.services.core_repo.audit')
@patch('caja.services._guardar')
@patch('caja.services.repo.cuentas_bloqueadas')
@patch('caja.services.repo.ReglaContable', side_effect=lambda: SimpleNamespace(pk=7))
class GuardarReglaTests(SimpleTestCase):
    def test_pareja_invalida_no_guarda_ni_audita(self, _modelo, cuentas, guardar, audit):
        casos = [('ACTIVO', 'GASTO', 'cuenta_haber_id'), ('GASTO', 'INGRESO', 'cuenta_debe_id')]
        for tipo_debe, tipo_haber, campo in casos:
            with self.subTest(campo=campo):
                cuentas.return_value = {1: SimpleNamespace(tipo=tipo_debe, activa=True),
                                        2: SimpleNamespace(tipo=tipo_haber, activa=True)}
                with self.assertRaises(ValidationError) as error:
                    services.guardar_regla.__wrapped__('u', {
                        'tipo': TipoOperacion.INGRESO, 'activa': True,
                        'cuenta_debe_id': 1, 'cuenta_haber_id': 2})
                self.assertEqual(list(error.exception.detail), [campo])
        guardar.assert_not_called()
        audit.assert_not_called()
