"""Rutas de caja que las pruebas anteriores no ejecutaban."""
from caja.models import ReglaContable
from caja.tests import Base


class RutasSinCubrirTests(Base):
    def test_admin_desactiva_una_regla(self):
        self.client.force_authenticate(self.admin)
        regla = ReglaContable.objects.get(concepto='CONSULTA', forma_pago='EFECTIVO')
        respuesta = self.client.patch(f'/api/caja/reglas/{regla.pk}/', {'activa': False}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        regla.refresh_from_db()
        self.assertFalse(regla.activa)

    def test_consulta_de_cuenta_por_id(self):
        cuenta = ReglaContable.objects.first().cuenta_debe
        respuesta = self.client.get(f'/api/caja/cuentas/{cuenta.pk}/')
        self.assertEqual((respuesta.status_code, respuesta.data['codigo']), (200, cuenta.codigo))

    def test_un_ingreso_no_aparece_como_egreso(self):
        pk = self.crear().data['id']
        self.assertEqual(self.client.get(f'/api/caja/egresos/{pk}/').status_code, 404)
