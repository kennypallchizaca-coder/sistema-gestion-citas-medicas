import threading
from datetime import date
from decimal import Decimal
from io import StringIO
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection, connections, transaction, IntegrityError
from django.test import skipUnlessDBFeature
from rest_framework.test import APIClient, APITestCase, APITransactionTestCase
from core.models import Profile, AuditEvent
from registros.models import Paciente, Receptor
from caja import services
from caja.models import CuentaContable, ReglaContable, Comprobante, Movimiento, Asiento, LineaAsiento

# Solo datos ficticios.
CLAVE='Example-password-587!'

class Datos:
    def preparar(self):
        def usuario(nombre,rol=None):
            u=get_user_model().objects.create_user(username=nombre,password=CLAVE)
            if rol: Profile.objects.create(user=u,role=rol)
            return u
        self.admin=usuario('admin','ADMIN')
        self.caja=usuario('caja','CASHIER')
        self.recepcion=usuario('recepcion','RECEPTION')
        self.doctor=usuario('doctor','DOCTOR')
        self.libre=usuario('libre')
        self.paciente=Paciente.objects.create(tipo_documento='CEDULA',numero_documento='0102030400',nombres='Paciente Ficticio',fecha_nacimiento=date(1990,1,1))
        self.receptor=Receptor.objects.create(paciente=self.paciente,razon_social='Empresa Ficticia S.A.',identificacion='0102030400001',direccion='Calle Ficticia 1')
        call_command('seed_caja',stdout=StringIO())
        self.client.force_authenticate(self.caja)

    def datos(self,**cambios):
        return {'clave_idempotencia':'pago-1','paciente_id':self.paciente.pk,'receptor_id':self.receptor.pk,'forma_pago':'EFECTIVO',
            'detalles':[{'concepto':'CONSULTA','valor':'20.00'},{'concepto':'PROCEDIMIENTO','valor':'15.00'}],**cambios}
    def crear(self,**cambios): return self.client.post('/api/caja/comprobantes/',self.datos(**cambios),format='json')
    def confirmar(self,pk): return self.client.post(f'/api/caja/comprobantes/{pk}/confirmar/')
    def reversar(self,pk,motivo='Cobro duplicado'): return self.client.post(f'/api/caja/comprobantes/{pk}/reverso/',{'motivo':motivo},format='json')
    def emitir(self,fecha=None,**cambios):
        pk=self.crear(**cambios).data['id']
        if fecha:
            with patch('django.utils.timezone.localdate',return_value=fecha): assert self.confirmar(pk).status_code==200
        else: assert self.confirmar(pk).status_code==200
        return pk
    def sin_efectos(self):
        self.assertEqual((Movimiento.objects.count(),Asiento.objects.count(),LineaAsiento.objects.count()),(0,0,0))

class Base(Datos,APITestCase):
    def setUp(self): self.preparar()

class CuentaReglaTests(Base):
    
    def test_haber_debe_ser_de_ingreso(self):
        self.client.force_authenticate(self.admin)
        debe=CuentaContable.objects.get(codigo='1.1.01')
        haber=CuentaContable.objects.get(codigo='1.1.02')
        response=self.client.post('/api/caja/reglas/',{'concepto':'OTRO','forma_pago':'EFECTIVO','descripcion':'x',
            'cuenta_debe_id':debe.pk,'cuenta_haber_id':haber.pk},format='json')
        self.assertEqual(response.status_code,400)
        self.assertIn('cuenta_haber_id',response.data)

    def test_admin_crea_cuenta_y_regla_con_auditoria(self):
        self.client.force_authenticate(self.admin)
        cuenta=self.client.post('/api/caja/cuentas/',{'codigo':'4.1.03','nombre':'Ingresos por certificados','tipo':'INGRESO'},format='json')
        self.assertEqual(cuenta.status_code,201)
        debe=CuentaContable.objects.get(codigo='1.1.01')
        regla=self.client.post('/api/caja/reglas/',{'concepto':'certificado','forma_pago':'EFECTIVO','descripcion':'Certificado',
            'cuenta_debe_id':debe.pk,'cuenta_haber_id':cuenta.data['id']},format='json')
        self.assertEqual(regla.status_code,201)
        self.assertEqual(regla.data['concepto'],'CERTIFICADO')
        self.assertTrue(AuditEvent.objects.filter(action='CUENTA_CREADA').exists())
        self.assertTrue(AuditEvent.objects.filter(action='REGLA_CREADA').exists())
    def test_tipo_no_cambia_con_regla_activa(self):
        self.client.force_authenticate(self.admin)
        cuenta=CuentaContable.objects.get(codigo='4.1.01')
        response=self.client.patch(f'/api/caja/cuentas/{cuenta.pk}/',{'tipo':'GASTO'},format='json')
        self.assertEqual(response.status_code,409)
        cuenta.refresh_from_db()
        self.assertEqual(cuenta.tipo,'INGRESO')

    def test_tipo_contable_publicado_no_se_reclasifica_tras_desactivar_reglas(self):
        self.emitir()
        self.client.force_authenticate(self.admin)
        cuenta=CuentaContable.objects.get(codigo='4.1.01')
        ReglaContable.objects.filter(cuenta_haber=cuenta).update(activa=False)
        response=self.client.patch(f'/api/caja/cuentas/{cuenta.pk}/',{'tipo':'GASTO'},format='json')
        self.assertEqual(response.status_code,409)
        self.assertEqual(LineaAsiento.objects.filter(cuenta=cuenta).values_list('cuenta__tipo',flat=True).get(),'INGRESO')

    def test_tipo_se_puede_corregir_antes_de_usar_la_cuenta(self):
        self.client.force_authenticate(self.admin)
        cuenta=CuentaContable.objects.create(codigo='5.3',nombre='Sin uso',tipo='ACTIVO')
        response=self.client.patch(f'/api/caja/cuentas/{cuenta.pk}/',{'tipo':'GASTO'},format='json')
        self.assertEqual(response.status_code,200)
        cuenta.refresh_from_db()
        self.assertEqual(cuenta.tipo,'GASTO')

    def test_regla_heredada_mal_configurada_no_contabiliza(self):
        pk=self.crear().data['id']
        CuentaContable.objects.filter(codigo='4.1.01').update(tipo='GASTO')
        self.assertEqual(self.confirmar(pk).status_code,400)
        self.assertEqual(Comprobante.objects.get(pk=pk).estado,'BORRADOR')
        self.sin_efectos()

    def test_codigo_y_regla_duplicados(self):
        self.client.force_authenticate(self.admin)
        response=self.client.post('/api/caja/cuentas/',{'codigo':'1.1.01','nombre':'Otra','tipo':'ACTIVO'},format='json')
        self.assertEqual(response.status_code,400)
        self.assertIn('codigo',response.data)
        regla=ReglaContable.objects.get(concepto='CONSULTA',forma_pago='EFECTIVO')
        response=self.client.post('/api/caja/reglas/',{'concepto':'CONSULTA','forma_pago':'EFECTIVO','descripcion':'x',
            'cuenta_debe_id':regla.cuenta_debe_id,'cuenta_haber_id':regla.cuenta_haber_id},format='json')
        self.assertEqual(response.status_code,400)
        self.assertEqual(ReglaContable.objects.count(),6)
    def test_regla_con_cuentas_iguales_o_inactivas(self):
        self.client.force_authenticate(self.admin)
        cuenta=CuentaContable.objects.get(codigo='1.1.01')
        datos={'concepto':'OTRO','forma_pago':'EFECTIVO','descripcion':'x','cuenta_debe_id':cuenta.pk,'cuenta_haber_id':cuenta.pk}
        self.assertEqual(self.client.post('/api/caja/reglas/',datos,format='json').status_code,400)
        otra=CuentaContable.objects.create(codigo='4.1.03',nombre='Ingreso sin reglas',tipo='INGRESO')
        self.assertEqual(self.client.patch(f'/api/caja/cuentas/{otra.pk}/',{'activa':False},format='json').status_code,200)
        datos['cuenta_haber_id']=otra.pk
        self.assertEqual(self.client.post('/api/caja/reglas/',datos,format='json').status_code,400)
    def test_seed_es_repetible(self):
        call_command('seed_caja',stdout=StringIO())
        self.assertEqual((CuentaContable.objects.count(),ReglaContable.objects.count()),(5,6))

class ComprobanteTests(Base):
    def test_ejemplo_20_mas_15_genera_asiento_cuadrado(self):
        creado=self.crear()
        self.assertEqual(creado.status_code,201)
        self.assertEqual((creado.data['total'],creado.data['estado'],creado.data['fecha']),('35.00','BORRADOR',None))
        self.sin_efectos()
        response=self.confirmar(creado.data['id'])
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.data['estado'],'CONFIRMADO')
        movimiento=Movimiento.objects.get()
        self.assertEqual((movimiento.tipo,movimiento.valor),('INGRESO',Decimal('35.00')))
        lineas=LineaAsiento.objects.filter(asiento__movimiento=movimiento)
        self.assertEqual(sum(l.debe for l in lineas),Decimal('35.00'))
        self.assertEqual(sum(l.haber for l in lineas),Decimal('35.00'))
        self.assertTrue(AuditEvent.objects.filter(action='COMPROBANTE_CONFIRMADO').exists())
    def test_repetir_confirmacion_no_duplica(self):
        pk=self.emitir()
        self.assertEqual(self.confirmar(pk).status_code,200)
        self.assertEqual((Movimiento.objects.count(),Asiento.objects.count()),(1,1))
    def test_misma_clave_no_duplica_el_pago(self):
        primero=self.crear()
        repetido=self.crear()
        self.assertEqual(repetido.status_code,200)
        self.assertEqual(repetido.data['id'],primero.data['id'])
        self.assertEqual(self.crear(forma_pago='TARJETA').status_code,409)
        self.assertEqual(Comprobante.objects.count(),1)
    def test_sin_regla_no_quedan_filas_parciales(self):
        pk=self.crear(detalles=[{'concepto':'CONSULTA','valor':'20.00'},{'concepto':'SIN_REGLA','valor':'1.00'}]).data['id']
        response=self.confirmar(pk)
        self.assertEqual(response.status_code,400)
        self.assertIn('regla',response.data)
        self.assertEqual(Comprobante.objects.get(pk=pk).estado,'BORRADOR')
        self.sin_efectos()
    def test_regla_o_cuenta_inactiva_impide_confirmar(self):
        pk=self.crear().data['id']
        CuentaContable.objects.filter(codigo='4.1.02').update(activa=False)
        self.assertEqual(self.confirmar(pk).status_code,400)
        self.sin_efectos()
    def test_valores_invalidos(self):
        for valor in ['0','-1','10.005','abc']:
            self.assertEqual(self.crear(detalles=[{'concepto':'CONSULTA','valor':valor}]).status_code,400,valor)
        self.assertEqual(self.crear(detalles=[]).status_code,400)
        self.assertEqual(self.crear(forma_pago='CHEQUE').status_code,400)
        self.assertFalse(Comprobante.objects.exists())
    def test_receptor_debe_ser_del_paciente(self):
        otro=Paciente.objects.create(tipo_documento='PASAPORTE',numero_documento='X1',nombres='Otro Ficticio',fecha_nacimiento=date(1991,1,1))
        ajeno=Receptor.objects.create(paciente=otro,razon_social='Ajeno',identificacion='9')
        response=self.crear(receptor_id=ajeno.pk)
        self.assertEqual(response.status_code,400)
        self.assertIn('receptor_id',response.data)
        self.assertIn('paciente_id',self.crear(paciente_id=999999).data)
    def test_conserva_datos_del_receptor_al_emitir(self):
        pk=self.emitir()
        Receptor.objects.filter(pk=self.receptor.pk).update(razon_social='Nombre corregido')
        self.assertEqual(self.client.get(f'/api/caja/comprobantes/{pk}/').data['receptor_razon_social'],'Empresa Ficticia S.A.')
    def test_falla_de_auditoria_revierte_la_confirmacion(self):
        pk=self.crear().data['id']
        with patch('core.repositories.audit',side_effect=RuntimeError('falla sintética')):
            with self.assertRaises(RuntimeError): services.confirmar_comprobante(self.caja,pk)
        self.assertEqual(Comprobante.objects.get(pk=pk).estado,'BORRADOR')
        self.sin_efectos()
    def test_base_impide_segundo_ingreso(self):
        pk=self.emitir()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Movimiento.objects.create(comprobante_id=pk,tipo='INGRESO',forma_pago='EFECTIVO',valor=1,fecha=date.today(),creado_por=self.caja)

class ReversoTests(Base):
    def test_reverso_conserva_el_original_y_es_unico(self):
        pk=self.emitir()
        original=Asiento.objects.get()
        antes=list(original.lineas.values_list('cuenta_id','debe','haber'))
        response=self.reversar(pk)
        self.assertEqual(response.status_code,200)
        self.assertEqual((response.data['estado'],response.data['motivo_anulacion']),('ANULADO','Cobro duplicado'))
        self.assertEqual(list(original.lineas.values_list('cuenta_id','debe','haber')),antes)
        inverso=Asiento.objects.get(original=original)
        self.assertEqual(list(inverso.lineas.values_list('cuenta_id','debe','haber')),[(c,h,d) for c,d,h in antes])
        self.assertEqual(self.reversar(pk).status_code,409)
        self.assertEqual(self.confirmar(pk).status_code,409)
        self.assertEqual(Movimiento.objects.count(),2)
    def test_reverso_exige_motivo_y_confirmacion(self):
        pk=self.crear().data['id']
        self.assertEqual(self.reversar(pk).status_code,409)
        self.confirmar(pk)
        self.assertEqual(self.client.post(f'/api/caja/comprobantes/{pk}/reverso/',{},format='json').status_code,400)
        self.assertEqual(self.reversar(999999).status_code,404)
        self.assertEqual(Movimiento.objects.count(),1)
    def test_reverso_usa_las_cuentas_del_original(self):
        pk=self.emitir()
        ReglaContable.objects.all().update(activa=False)
        CuentaContable.objects.all().update(activa=False)
        self.assertEqual(self.reversar(pk).status_code,200)
    def test_falla_de_auditoria_revierte_el_reverso(self):
        pk=self.emitir()
        with patch('core.repositories.audit',side_effect=RuntimeError('falla sintética')):
            with self.assertRaises(RuntimeError): services.reversar_comprobante(self.caja,pk,'x')
        self.assertEqual(Comprobante.objects.get(pk=pk).estado,'CONFIRMADO')
        self.assertEqual((Movimiento.objects.count(),Asiento.objects.count()),(1,1))

class ReporteTests(Base):
    def setUp(self):
        super().setUp()
        self.primero=self.emitir(date(2026,12,1),clave_idempotencia='a')
        self.segundo=self.emitir(date(2026,12,5),clave_idempotencia='b',forma_pago='TARJETA',detalles=[{'concepto':'CONSULTA','valor':'10.00'}])
        self.crear(clave_idempotencia='borrador')
        with patch('django.utils.timezone.localdate',return_value=date(2026,12,10)): self.reversar(self.primero)
    def test_libro_diario_rango_inclusivo_y_cuadrado(self):
        data=self.client.get('/api/caja/libro-diario/?desde=2026-12-05&hasta=2026-12-10').data
        self.assertEqual([a['fecha'] for a in data['asientos']],['2026-12-05','2026-12-10'])
        self.assertEqual((data['total_debe'],data['total_haber']),('45.00','45.00'))
        self.assertEqual(data['asientos'][1]['tipo'],'REVERSO')
        vacio=self.client.get('/api/caja/libro-diario/?desde=2025-01-01&hasta=2025-01-02').data
        self.assertEqual((vacio['asientos'],vacio['total_debe']),([],'0.00'))
    def test_resumen_incluye_reversos(self):
        data=self.client.get('/api/caja/resumen/?desde=2026-12-01&hasta=2026-12-10').data
        self.assertEqual((data['ingresos'],data['reversos'],data['neto']),('45.00','35.00','10.00'))
        self.assertEqual([(f['forma_pago'],f['neto']) for f in data['por_forma_pago']],[('EFECTIVO','0.00'),('TARJETA','10.00')])
        data=self.client.get('/api/caja/resumen/?desde=2026-12-01&hasta=2026-12-05&forma_pago=EFECTIVO').data
        self.assertEqual((data['ingresos'],data['reversos'],data['neto']),('35.00','0.00','35.00'))
    def test_libro_usa_una_lectura_para_filas_y_totales(self):
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as lecturas:
            data=services.libro_diario({'desde':date(2026,12,1),'hasta':date(2026,12,10)})
        consultas=[q['sql'] for q in lecturas if 'caja_' in q['sql']]
        self.assertEqual(len(consultas),1,consultas)
        self.assertEqual(len(data['asientos']),3)
        for key in ('debe','haber'):
            self.assertEqual(data['total_'+key],sum(l[key] for a in data['asientos'] for l in a['lineas']))
        self.assertEqual(data['total_debe'],data['total_haber'])

    def test_resumen_usa_una_lectura_y_coincide_con_formas(self):
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as lecturas:
            data=services.resumen({'desde':date(2026,12,1),'hasta':date(2026,12,10)})
        consultas=[q['sql'] for q in lecturas if 'caja_' in q['sql']]
        self.assertEqual(len(consultas),1,consultas)
        self.assertEqual([grupo['forma_pago'] for grupo in data['por_forma_pago']],['EFECTIVO','TARJETA'])
        for key in ('ingresos','egresos','reversos','reversos_egresos','neto'):
            self.assertEqual(data[key],sum(grupo[key] for grupo in data['por_forma_pago']))

    def test_filtros_de_listas(self):
        self.assertEqual(self.client.get('/api/caja/comprobantes/').data['count'],3)
        self.assertEqual(self.client.get('/api/caja/comprobantes/?estado=ANULADO').data['count'],1)
        self.assertEqual(self.client.get('/api/caja/comprobantes/?desde=2026-12-05&hasta=2026-12-05').data['count'],1)
        self.assertEqual(self.client.get('/api/caja/movimientos/?forma_pago=EFECTIVO').data['count'],2)
        for ruta in ['comprobantes','movimientos','libro-diario','resumen','comprobantes/pdf']:
            self.assertEqual(self.client.get(f'/api/caja/{ruta}/?desde=2026-12-10&hasta=2026-12-01').status_code,400,ruta)
            self.assertEqual(self.client.get(f'/api/caja/{ruta}/?desde=ayer').status_code,400,ruta)
    def test_total_neto_excluye_anulados_y_borradores(self):
        reporte=services.reporte_comprobantes({})
        self.assertEqual(len(reporte['comprobantes']),3)
        self.assertEqual((reporte['total_emitido'],reporte['total_anulado'],reporte['total_neto']),(Decimal('45.00'),Decimal('35.00'),Decimal('10.00')))
        self.assertEqual(services.reporte_comprobantes({'forma_pago':'EFECTIVO'})['total_neto'],Decimal('0.00'))
    def test_pdf_respeta_filtros(self):
        with patch('reportlab.rl_config.pageCompression',0):
            response=self.client.get('/api/caja/comprobantes/pdf/?forma_pago=TARJETA')
        self.assertEqual((response.status_code,response['Content-Type']),(200,'application/pdf'))
        self.assertTrue(response.content.startswith(b'%PDF'))
        self.assertIn(f'CMP-{self.segundo:06d}'.encode(),response.content)
        self.assertNotIn(f'CMP-{self.primero:06d}'.encode(),response.content)
        self.assertIn(b'USD 10.00',response.content)
    def test_pdf_acepta_la_cabecera_que_envia_swagger(self):
        response=self.client.get('/api/caja/comprobantes/pdf/',HTTP_ACCEPT='application/pdf')
        self.assertEqual((response.status_code,response['Content-Type']),(200,'application/pdf'))
        error=self.client.get('/api/caja/comprobantes/pdf/?desde=ayer',HTTP_ACCEPT='application/pdf')
        self.assertEqual((error.status_code,error['Content-Type']),(400,'application/json'))
    def test_pdf_sin_resultados_y_con_texto_especial(self):
        Comprobante.objects.filter(pk=self.segundo).update(receptor_razon_social='<b>Sin cerrar & ñ')
        self.assertEqual(self.client.get('/api/caja/comprobantes/pdf/').status_code,200)
        self.assertEqual(self.client.get('/api/caja/comprobantes/pdf/?desde=2025-01-01&hasta=2025-01-01').status_code,200)

class PermisoTests(Base):
    LECTURAS=['cuentas','reglas','comprobantes','movimientos','libro-diario','resumen','comprobantes/pdf']
    def test_sin_sesion_401(self):
        self.client=APIClient()
        for ruta in self.LECTURAS: self.assertEqual(self.client.get(f'/api/caja/{ruta}/').status_code,401,ruta)
        self.assertEqual(self.crear().status_code,401)
    def test_otros_perfiles_403(self):
        pk=self.emitir()
        for user in [self.recepcion,self.doctor,self.libre]:
            self.client.force_authenticate(user)
            for ruta in self.LECTURAS: self.assertEqual(self.client.get(f'/api/caja/{ruta}/').status_code,403,ruta)
            self.assertEqual(self.crear(clave_idempotencia='x').status_code,403)
            self.assertEqual(self.confirmar(pk).status_code,403)
            self.assertEqual(self.reversar(pk).status_code,403)
    def test_caja_no_modifica_cuentas_ni_reglas(self):
        cuenta=CuentaContable.objects.first(); regla=ReglaContable.objects.first()
        self.assertEqual(self.client.post('/api/caja/cuentas/',{},format='json').status_code,403)
        self.assertEqual(self.client.patch(f'/api/caja/cuentas/{cuenta.pk}/',{'activa':False},format='json').status_code,403)
        self.assertEqual(self.client.patch(f'/api/caja/reglas/{regla.pk}/',{'activa':False},format='json').status_code,403)

@skipUnlessDBFeature('has_select_for_update')
class ConcurrenciaTests(Datos,APITransactionTestCase):
    def setUp(self): self.preparar()
    def simultaneas(self,operacion):
        """Ejecuta la operación en dos conexiones reales al mismo tiempo."""
        barrera=threading.Barrier(2); resultados=[]
        def tarea():
            try:
                barrera.wait(timeout=10)
                resultados.append(operacion())
            except Exception as exc: resultados.append(exc)
            finally: connections.close_all()
        hilos=[threading.Thread(target=tarea) for _ in range(2)]
        for hilo in hilos: hilo.start()
        for hilo in hilos: hilo.join(timeout=30)
        return resultados
    def test_dos_confirmaciones_simultaneas(self):
        pk=self.crear().data['id']
        resultados=self.simultaneas(lambda: services.confirmar_comprobante(self.caja,pk).estado)
        self.assertEqual(resultados,['CONFIRMADO','CONFIRMADO'])
        self.assertEqual((Movimiento.objects.count(),Asiento.objects.count()),(1,1))
    def test_dos_reversos_simultaneos(self):
        pk=self.emitir()
        resultados=self.simultaneas(lambda: services.reversar_comprobante(self.caja,pk,'x').estado)
        self.assertEqual(sorted(type(r).__name__ for r in resultados),['Conflicto','str'])
        self.assertEqual((Movimiento.objects.count(),Asiento.objects.count()),(2,2))
    def test_confirmaciones_simultaneas_de_egreso_no_duplican_asiento(self):
        call_command('seed_caja',con_egresos=True,stdout=StringIO())
        creado=self.client.post('/api/caja/egresos/',{'clave_idempotencia':'egreso-simultaneo','beneficiario':'Proveedor Ficticio',
            'forma_pago':'EFECTIVO','detalles':[{'concepto':'MATERIALES','cantidad':2,'precio_unitario':'2.50'}]},format='json')
        self.assertEqual(creado.status_code,201,creado.data)
        pk=creado.data['id']
        resultados=self.simultaneas(lambda: services.confirmar_comprobante(self.caja,pk,'EGRESO').estado)
        self.assertEqual(resultados,['CONFIRMADO','CONFIRMADO'])
        self.assertEqual((Movimiento.objects.count(),Asiento.objects.count()),(1,1))
        self.assertEqual(Movimiento.objects.get().tipo,'EGRESO')

    def test_dos_creaciones_simultaneas_con_la_misma_clave(self):
        from caja import serializers
        entrada=serializers.ComprobanteInput(data=self.datos()); entrada.is_valid(raise_exception=True)
        resultados=self.simultaneas(lambda: services.crear_comprobante(self.caja,dict(entrada.validated_data))[0].pk)
        self.assertEqual(resultados[0],resultados[1],resultados)
        self.assertEqual(Comprobante.objects.count(),1)

class CierreFinancieroTests(Base):
    def test_cuenta_activa_con_regla_no_se_desactiva(self):
        self.client.force_authenticate(self.admin)
        cuenta=CuentaContable.objects.get(codigo='4.1.01')
        respuesta=self.client.patch(f'/api/caja/cuentas/{cuenta.pk}/',{'activa':False},format='json')
        self.assertEqual(respuesta.status_code,409)
        cuenta.refresh_from_db()
        self.assertTrue(cuenta.activa)

    def test_detalle_calcula_importe_y_distingue_cantidad_en_idempotencia(self):
        detalle={'concepto':'CONSULTA','cantidad':3,'precio_unitario':'7.50'}
        respuesta=self.crear(detalles=[detalle])
        self.assertEqual(respuesta.status_code,201,respuesta.data)
        self.assertEqual(respuesta.data['total'],'22.50')
        self.assertEqual(respuesta.data['detalles'][0]['precio_unitario'],'7.50')
        self.assertEqual(respuesta.data['detalles'][0]['cantidad'],3)
        self.assertEqual(self.crear(detalles=[detalle]).status_code,200)
        self.assertEqual(self.crear(detalles=[{**detalle,'cantidad':1,'precio_unitario':'22.50'}]).status_code,409)
        self.assertEqual(self.crear(clave_idempotencia='importe-falso',detalles=[{**detalle,'valor':'1.00'}]).status_code,400)

    def preparar_egreso(self):
        self.client.force_authenticate(self.admin)
        gasto=CuentaContable.objects.create(codigo='5.2.01',nombre='Materiales',tipo='GASTO')
        caja=CuentaContable.objects.get(codigo='1.1.01')
        regla=self.client.post('/api/caja/reglas/',{'tipo':'EGRESO','concepto':'MATERIALES','forma_pago':'EFECTIVO',
            'descripcion':'Compra de materiales','cuenta_debe_id':gasto.pk,'cuenta_haber_id':caja.pk},format='json')
        self.assertEqual(regla.status_code,201,regla.data)
        self.client.force_authenticate(self.caja)
        return {'clave_idempotencia':'egreso-1','beneficiario':'Proveedor Ficticio','forma_pago':'EFECTIVO',
            'detalles':[{'concepto':'MATERIALES','cantidad':2,'precio_unitario':'3.75'}]}

    def test_egreso_confirmado_y_reverso_sin_duplicar_con_asiento_inverso(self):
        datos=self.preparar_egreso()
        crear=lambda payload:self.client.post('/api/caja/egresos/',payload,format='json')
        primero=crear(datos)
        self.assertEqual(primero.status_code,201,primero.data)
        self.assertEqual(crear(datos).data['id'],primero.data['id'])
        self.assertEqual(crear({**datos,'beneficiario':'Otro proveedor'}).status_code,409)
        pk=primero.data['id']
        self.sin_efectos()
        self.assertEqual(self.confirmar(pk).status_code,404)
        confirmar=f'/api/caja/egresos/{pk}/confirmar/'
        self.assertEqual(self.client.post(confirmar).status_code,200)
        self.assertEqual(self.client.post(confirmar).status_code,200)
        original=Asiento.objects.get(movimiento__tipo='EGRESO')
        antes=list(original.lineas.values_list('cuenta__tipo','debe','haber'))
        self.assertEqual(antes,[('GASTO',Decimal('7.50'),0),('ACTIVO',0,Decimal('7.50'))])
        resumen=self.client.get('/api/caja/resumen/').data
        self.assertEqual((resumen['egresos'],resumen['neto']),('7.50','-7.50'))
        reverso=f'/api/caja/egresos/{pk}/reverso/'
        self.assertEqual(self.client.post(reverso,{'motivo':'Pago duplicado'},format='json').status_code,200)
        self.assertEqual(self.client.post(reverso,{'motivo':'Pago duplicado'},format='json').status_code,409)
        inverso=Asiento.objects.get(original=original)
        self.assertEqual(list(inverso.lineas.values_list('cuenta__tipo','debe','haber')),[(t,h,d) for t,d,h in antes])
        self.assertEqual(list(original.lineas.values_list('cuenta__tipo','debe','haber')),antes)
        resumen=self.client.get('/api/caja/resumen/').data
        self.assertEqual((resumen['reversos_egresos'],resumen['neto']),('7.50','0.00'))

    def test_egreso_con_regla_faltante_no_crea_movimiento(self):
        datos=self.preparar_egreso()
        datos['detalles'][0]['concepto']='NO_EXISTE'
        creado=self.client.post('/api/caja/egresos/',datos,format='json')
        self.assertEqual(creado.status_code,201)
        self.assertEqual(self.client.post(f"/api/caja/egresos/{creado.data['id']}/confirmar/").status_code,400)
        self.assertEqual(Comprobante.objects.get(pk=creado.data['id']).estado,'BORRADOR')
        self.sin_efectos()

    def test_falla_de_auditoria_revierte_la_confirmacion_del_egreso(self):
        datos=self.preparar_egreso()
        creado=self.client.post('/api/caja/egresos/',datos,format='json')
        self.assertEqual(creado.status_code,201)
        pk=creado.data['id']
        with patch('core.repositories.audit',side_effect=RuntimeError('falla sintética')):
            with self.assertRaises(RuntimeError): services.confirmar_comprobante(self.caja,pk,'EGRESO')
        self.sin_efectos()
        self.assertEqual(Comprobante.objects.get(pk=pk).estado,'BORRADOR')

    def test_contabilidad_lee_sin_operar_caja(self):
        Profile.objects.filter(user=self.caja).update(role='ACCOUNTING')
        self.client.force_authenticate(get_user_model().objects.get(pk=self.caja.pk))
        for ruta in ['libro-diario','resumen','comprobantes/pdf']:
            self.assertEqual(self.client.get(f'/api/caja/{ruta}/').status_code,200,ruta)
        self.assertEqual(self.crear().status_code,403)

    def test_pdf_tiene_las_mismas_filas_y_audita_exportacion(self):
        activo=self.emitir()
        borrador=self.crear(clave_idempotencia='borrador-pdf').data['id']
        anulado=self.emitir(clave_idempotencia='anulado-pdf')
        self.reversar(anulado)
        for filtro in ['', '?estado=CONFIRMADO', '?estado=BORRADOR', '?estado=ANULADO']:
            resultados=self.client.get('/api/caja/comprobantes/'+filtro).data['results']
            with patch('reportlab.rl_config.pageCompression',0):
                pdf=self.client.get('/api/caja/comprobantes/pdf/'+filtro)
            self.assertEqual(pdf.status_code,200)
            ids={r['id'] for r in resultados}
            for pk in [activo,borrador,anulado]:
                self.assertEqual(f'CMP-{pk:06d}'.encode() in pdf.content,pk in ids,filtro)
        eventos=AuditEvent.objects.filter(action='COMPROBANTES_PDF_EXPORTADO',actor=self.caja)
        self.assertEqual(eventos.count(),4)
        self.assertTrue(any(e.details['filtros']=={'estado':'BORRADOR'} and e.details['cantidad']==1 for e in eventos))


class MonedaConfiguradaTests(Base):
    def test_pdf_y_resumen_aplican_moneda_configurada_antes_de_operar(self):
        self.client.force_authenticate(self.admin)
        response=self.client.put('/api/parameters/',{'duration_minutes':30,'currency':'EUR'},format='json')
        self.assertEqual(response.status_code,200,response.data)
        self.client.force_authenticate(self.caja)
        self.emitir()
        with patch('reportlab.rl_config.pageCompression',0):
            response=self.client.get('/api/caja/comprobantes/pdf/')
        self.assertIn(b'EUR 35.00',response.content)
        self.assertEqual(self.client.get('/api/caja/resumen/').data['moneda'],'EUR')

    def test_no_reetiqueta_importes_existentes(self):
        self.emitir()
        self.client.force_authenticate(self.admin)
        response=self.client.put('/api/parameters/',{'duration_minutes':30,'currency':'EUR'},format='json')
        self.assertEqual(response.status_code,400,response.data)
        self.assertEqual(self.client.get('/api/parameters/').data['currency'],'USD')
