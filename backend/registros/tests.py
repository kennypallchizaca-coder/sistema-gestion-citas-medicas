from datetime import date, timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase
from core.models import Profile, AuditEvent
from registros.models import Paciente, Receptor, Medico
from registros import services
from registros.validadores import cedula_valida

# Solo datos ficticios. 0102030400 es una cédula válida; 0102030405 falla el dígito verificador.
PACIENTE={'tipo_documento':'CEDULA','numero_documento':'0102030400','nombres':'Paciente Ficticio','fecha_nacimiento':'1990-01-01','contacto':'099000000'}
RECEPTOR={'razon_social':'Empresa Ficticia S.A.','identificacion':'0102030400001','direccion':'Calle Ficticia 1','contacto':'072000000'}
MEDICO={'documento':'1100000001','nombres':'Médico Ficticio','especialidad':'Medicina general','identificador_profesional':'MSP-0001'}
COLABORADOR={'documento':'1100000009','nombres':'Colaborador Ficticio','rol':'Enfermería'}

class RegistrosBase(APITestCase):
    def setUp(self):
        User=get_user_model()
        def usuario(nombre,rol=None):
            u=User.objects.create_user(username=nombre,password='Example-password-587!')
            if rol: Profile.objects.create(user=u,role=rol)
            return u
        self.admin=usuario('admin','ADMIN')
        self.recepcion=usuario('recepcion','RECEPTION')
        self.doctor=usuario('doctor','DOCTOR')
        self.caja=usuario('caja','CASHIER')
        self.libre=usuario('libre')
    def crear_paciente(self,**cambios):
        self.client.force_authenticate(self.recepcion)
        return self.client.post('/api/pacientes/',{**PACIENTE,**cambios},format='json')
    def crear_receptor(self,paciente_id,**cambios):
        self.client.force_authenticate(self.recepcion)
        return self.client.post(f'/api/pacientes/{paciente_id}/receptores/',{**RECEPTOR,**cambios},format='json')
    def crear_medico(self,**cambios):
        self.client.force_authenticate(self.admin)
        return self.client.post('/api/medicos/',{**MEDICO,**cambios},format='json')
    def crear_colaborador(self,**cambios):
        self.client.force_authenticate(self.admin)
        return self.client.post('/api/colaboradores/',{**COLABORADOR,**cambios},format='json')

class PacienteTests(RegistrosBase):
    def test_crear_conserva_ceros(self):
        response=self.crear_paciente()
        self.assertEqual(response.status_code,201)
        self.assertEqual(response.data['numero_documento'],'0102030400')
        self.assertEqual(Paciente.objects.get(pk=response.data['id']).numero_documento,'0102030400')
    def test_documento_duplicado_mismo_tipo(self):
        self.assertEqual(self.crear_paciente().status_code,201)
        response=self.crear_paciente()
        self.assertEqual(response.status_code,400)
        self.assertIn('numero_documento',response.data)
        self.assertEqual(self.crear_paciente(tipo_documento='PASAPORTE').status_code,201)
    def test_cedula_invalida(self):
        response=self.crear_paciente(numero_documento='0102030405')
        self.assertEqual(response.status_code,400)
        self.assertIn('numero_documento',response.data)
        self.assertFalse(Paciente.objects.exists())
    def test_cedula_prefijo_30_exterior(self):
        response=self.crear_paciente(numero_documento='3000000004')
        self.assertEqual(response.status_code,201)
        self.assertEqual(response.data['numero_documento'],'3000000004')
    def test_fecha_nacimiento_futura(self):
        manana=(timezone.localdate()+timedelta(days=1)).isoformat()
        response=self.crear_paciente(fecha_nacimiento=manana)
        self.assertEqual(response.status_code,400)
        self.assertIn('fecha_nacimiento',response.data)
    def test_nombres_vacios(self):
        for nombres in ['','   ']:
            response=self.crear_paciente(nombres=nombres)
            self.assertEqual(response.status_code,400)
            self.assertIn('nombres',response.data)
        self.assertFalse(Paciente.objects.exists())
    def test_paciente_inexistente_404(self):
        self.client.force_authenticate(self.recepcion)
        self.assertEqual(self.client.get('/api/pacientes/999999/').status_code,404)
    def test_correccion_auditada(self):
        pk=self.crear_paciente().data['id']
        response=self.client.patch(f'/api/pacientes/{pk}/',{'nombres':'Paciente Corregido'},format='json')
        self.assertEqual(response.status_code,200)
        evento=AuditEvent.objects.first()
        self.assertEqual(evento.action,'PACIENTE_ACTUALIZADO')
        self.assertEqual(evento.actor,self.recepcion)
        self.assertEqual(evento.details,{'cambios':{'nombres':{'anterior':'Paciente Ficticio','nuevo':'Paciente Corregido'}}})
    def test_patch_sin_cambios_no_audita(self):
        pk=self.crear_paciente().data['id']
        eventos=AuditEvent.objects.count()
        self.assertEqual(self.client.patch(f'/api/pacientes/{pk}/',{'nombres':'Paciente Ficticio'},format='json').status_code,200)
        self.assertEqual(AuditEvent.objects.count(),eventos)
    def test_patch_tipo_y_numero_juntos(self):
        pk=self.crear_paciente().data['id']
        self.assertEqual(self.client.patch(f'/api/pacientes/{pk}/',{'tipo_documento':'PASAPORTE'},format='json').status_code,400)
        self.assertEqual(self.client.patch(f'/api/pacientes/{pk}/',{'numero_documento':'0102030400'},format='json').status_code,400)

class CedulaValidaTests(SimpleTestCase):
    def test_provincias_validas(self):
        # 30: ecuatorianos inscritos en el exterior.
        for numero in ['0102030400','3000000004']:
            self.assertTrue(cedula_valida(numero),numero)
    def test_provincias_inexistentes(self):
        # 2500000001 y 2900000007 tienen el dígito verificador correcto: solo los rechaza la provincia.
        for numero in ['2500000000','2900000000','2500000001','2900000007']:
            self.assertFalse(cedula_valida(numero),numero)
    def test_digito_verificador_incorrecto(self):
        self.assertFalse(cedula_valida('0102030405'))

class ReceptorTests(RegistrosBase):
    def setUp(self):
        super().setUp()
        self.paciente_a=self.crear_paciente().data['id']
        self.paciente_b=self.crear_paciente(tipo_documento='PASAPORTE',numero_documento='P0000001',nombres='Otro Paciente').data['id']
    def test_crear_no_modifica_paciente(self):
        antes=Paciente.objects.filter(pk=self.paciente_a).values().get()
        self.assertEqual(self.crear_receptor(self.paciente_a).status_code,201)
        self.assertEqual(Paciente.objects.filter(pk=self.paciente_a).values().get(),antes)
    def test_receptor_duplicado_mismo_paciente(self):
        self.assertEqual(self.crear_receptor(self.paciente_a).status_code,201)
        response=self.crear_receptor(self.paciente_a,razon_social='Otra razón social')
        self.assertEqual(response.status_code,400)
        self.assertIn('identificacion',response.data)
        self.assertEqual(self.crear_receptor(self.paciente_b).status_code,201)
    def test_paciente_inexistente(self):
        self.assertEqual(self.crear_receptor(999999).status_code,404)
        self.assertEqual(self.client.get('/api/pacientes/999999/receptores/').status_code,404)
    def test_receptor_de_otro_paciente(self):
        receptor=self.crear_receptor(self.paciente_a).data['id']
        response=self.client.patch(f'/api/pacientes/{self.paciente_b}/receptores/{receptor}/',{'direccion':'Otra calle'},format='json')
        self.assertEqual(response.status_code,404)
        self.assertEqual(Receptor.objects.get(pk=receptor).direccion,RECEPTOR['direccion'])
    def test_paciente_en_cuerpo_se_ignora(self):
        response=self.crear_receptor(self.paciente_a,paciente=self.paciente_b)
        self.assertEqual(response.status_code,201)
        self.assertEqual(response.data['paciente_id'],self.paciente_a)
    def test_corregir_receptor(self):
        receptor=self.crear_receptor(self.paciente_a).data['id']
        response=self.client.patch(f'/api/pacientes/{self.paciente_a}/receptores/{receptor}/',{'direccion':'Calle Ficticia 2'},format='json')
        self.assertEqual(response.status_code,200)
        evento=AuditEvent.objects.first()
        self.assertEqual(evento.action,'RECEPTOR_ACTUALIZADO')
        self.assertEqual(evento.details,{'cambios':{'direccion':{'anterior':'Calle Ficticia 1','nuevo':'Calle Ficticia 2'}}})

class ColaboradorMedicoTests(RegistrosBase):
    def test_medico_sin_rol(self):
        response=self.crear_medico()
        self.assertEqual(response.status_code,201)
        self.assertEqual(response.data['rol'],'Médico')
    def test_duplicados(self):
        self.assertEqual(self.crear_medico().status_code,201)
        response=self.crear_medico(documento='1100000002')
        self.assertEqual(response.status_code,400)
        self.assertIn('identificador_profesional',response.data)
        response=self.crear_medico(identificador_profesional='MSP-0002')
        self.assertEqual(response.status_code,400)
        self.assertIn('documento',response.data)
        response=self.crear_colaborador(documento=MEDICO['documento'])
        self.assertEqual(response.status_code,400)
        self.assertIn('documento',response.data)
    def test_desactivar_medico(self):
        pk=self.crear_medico().data['id']
        response=self.client.post(f'/api/medicos/{pk}/desactivar/')
        self.assertEqual(response.status_code,200)
        self.assertFalse(response.data['activo'])
        evento=AuditEvent.objects.first()
        self.assertEqual(evento.action,'MEDICO_DESACTIVADO')
        self.assertEqual(evento.details,{'cambios':{'activo':{'anterior':True,'nuevo':False}}})
        response=self.client.get(f'/api/medicos/{pk}/')
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.data['nombres'],MEDICO['nombres'])
    def test_desactivar_colaborador(self):
        pk=self.crear_colaborador().data['id']
        response=self.client.post(f'/api/colaboradores/{pk}/desactivar/')
        self.assertEqual(response.status_code,200)
        self.assertFalse(response.data['activo'])
        self.assertEqual(AuditEvent.objects.first().action,'COLABORADOR_DESACTIVADO')
    def test_medico_activo_contrato(self):
        pk=self.crear_medico().data['id']
        self.assertEqual(services.medico_activo(pk).pk,pk)
        services.desactivar_medico(self.admin,pk)
        with self.assertRaises(ValidationError) as error: services.medico_activo(pk)
        self.assertIn('medico',error.exception.detail)
        with self.assertRaises(ValidationError) as error: services.medico_activo(999999)
        self.assertIn('medico',error.exception.detail)
    def test_medico_por_ruta_de_colaboradores(self):
        pk=self.crear_medico().data['id']
        self.assertEqual(self.client.patch(f'/api/colaboradores/{pk}/',{'nombres':'Otro nombre'},format='json').status_code,400)
        self.assertEqual(self.client.post(f'/api/colaboradores/{pk}/desactivar/').status_code,400)
        medico=Medico.objects.get(pk=pk)
        self.assertEqual(medico.nombres,MEDICO['nombres'])
        self.assertTrue(medico.activo)
    def test_activo_e_id_se_ignoran(self):
        for response in [self.crear_medico(activo=False,id=999),self.crear_colaborador(activo=False,id=998)]:
            self.assertEqual(response.status_code,201)
            self.assertTrue(response.data['activo'])
            self.assertNotIn(response.data['id'],[998,999])

class PermisoTests(RegistrosBase):
    RUTAS=['/api/pacientes/','/api/colaboradores/','/api/medicos/']
    def test_sin_token_401(self):
        for ruta in self.RUTAS: self.assertEqual(self.client.get(ruta).status_code,401)
    def test_caja_solo_lee_pacientes_y_receptores(self):
        pk=self.crear_paciente().data['id']
        receptor=self.crear_receptor(pk).data['id']
        self.client.force_authenticate(self.caja)
        for ruta in ['/api/pacientes/',f'/api/pacientes/{pk}/',f'/api/pacientes/{pk}/receptores/']:
            self.assertEqual(self.client.get(ruta).status_code,200)
        self.assertEqual(self.client.post('/api/pacientes/',{**PACIENTE,'tipo_documento':'PASAPORTE'},format='json').status_code,403)
        self.assertEqual(self.client.patch(f'/api/pacientes/{pk}/',{'nombres':'Otro'},format='json').status_code,403)
        self.assertEqual(self.client.post(f'/api/pacientes/{pk}/receptores/',{**RECEPTOR,'identificacion':'1'},format='json').status_code,403)
        self.assertEqual(self.client.patch(f'/api/pacientes/{pk}/receptores/{receptor}/',{'direccion':'Otra'},format='json').status_code,403)
        for ruta in ['/api/colaboradores/','/api/medicos/']:
            self.assertEqual(self.client.get(ruta).status_code,403)
            self.assertEqual(self.client.post(ruta,{},format='json').status_code,403)
    def test_doctor_lee_pacientes(self):
        self.client.force_authenticate(self.doctor)
        self.assertEqual(self.client.get('/api/pacientes/').status_code,200)
        self.assertEqual(self.client.post('/api/pacientes/',PACIENTE,format='json').status_code,403)
        self.assertEqual(self.client.get('/api/colaboradores/').status_code,403)
    def test_recepcion_no_crea_medicos(self):
        self.client.force_authenticate(self.recepcion)
        self.assertEqual(self.client.post('/api/medicos/',MEDICO,format='json').status_code,403)
        self.assertEqual(self.client.get('/api/medicos/').status_code,200)
    def test_usuario_id_solo_admin(self):
        response=self.crear_paciente(usuario_id=self.libre.pk)
        self.assertEqual(response.status_code,403)
        self.assertFalse(Paciente.objects.exists())
    def test_usuario_ya_vinculado(self):
        self.assertEqual(self.crear_colaborador(usuario_id=self.libre.pk).status_code,201)
        response=self.crear_colaborador(documento='1100000010',usuario_id=self.libre.pk)
        self.assertEqual(response.status_code,400)
        self.assertIn('usuario_id',response.data)

class IntegridadTests(RegistrosBase):
    def test_rollback_si_falla_auditoria(self):
        datos={**PACIENTE,'fecha_nacimiento':date(1990,1,1)}
        with patch('core.repositories.audit',side_effect=RuntimeError('synthetic failure')):
            with self.assertRaises(RuntimeError):
                services.guardar_paciente(self.recepcion,datos)
        self.assertFalse(Paciente.objects.exists())
