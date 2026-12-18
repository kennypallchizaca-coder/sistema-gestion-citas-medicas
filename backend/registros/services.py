from datetime import date
from django.db import transaction, IntegrityError, models
from django.utils import timezone
from rest_framework.exceptions import ValidationError, NotFound
from core import repositories as core_repo
from . import repositories as repo

UNICOS={
    'paciente_documento_unico':('numero_documento','Ya existe un paciente con ese tipo y número de documento.'),
    'registros_paciente_usuario_id_key':('usuario_id','El usuario ya está vinculado a otro paciente.'),
    'receptor_paciente_identificacion_unico':('identificacion','El paciente ya tiene un receptor con esa identificación.'),
    'registros_colaborador_documento_key':('documento','Ya existe un colaborador con ese documento.'),
    'registros_colaborador_usuario_id_key':('usuario_id','El usuario ya está vinculado a otro colaborador.'),
    'registros_medico_identificador_profesional_key':('identificador_profesional','Ya existe un médico con ese identificador profesional.'),
}

def _error(exc):
    diag=getattr(exc.__cause__,'diag',None)
    nombre=getattr(diag,'constraint_name',None) or ''
    if nombre in UNICOS:
        campo,mensaje=UNICOS[nombre]
        return ValidationError({campo:mensaje})
    if nombre.endswith('_no_vacio'): return ValidationError({nombre.split('_',1)[1].removesuffix('_no_vacio'):'Campo obligatorio.'})
    columna=getattr(diag,'column_name',None)
    if columna: return ValidationError({columna:'Campo obligatorio.'})
    return ValidationError({'detail':'Datos en conflicto.'})

def _json(valor):
    if isinstance(valor,models.Model): return valor.pk
    if isinstance(valor,date): return valor.isoformat()
    return valor

def _guardar(actor,obj,data,entidad,accion='ACTUALIZADO'):
    creado=obj.pk is None
    cambios={}
    for campo,valor in data.items():
        anterior=getattr(obj,campo)
        if creado or anterior!=valor:
            cambios[campo]={'anterior':_json(anterior),'nuevo':_json(valor)}
            setattr(obj,campo,valor)
    if not creado and not cambios: return obj
    try:
        with transaction.atomic(): obj.save()
    except IntegrityError as exc: raise _error(exc)
    details={'campos':sorted(data.keys())} if creado else {'cambios':cambios}
    core_repo.audit(actor,f"{entidad.upper()}_{'CREADO' if creado else accion}",entidad,obj.pk,details)
    return obj

# Pacientes (RF04)
def listar_pacientes(): return repo.pacientes()
def obtener_paciente(pk):
    try: return repo.paciente_by_id(pk)
    except repo.Paciente.DoesNotExist: raise NotFound('Paciente inexistente.')

@transaction.atomic
def guardar_paciente(actor,data,pk=None):
    data=dict(data)
    if data.get('fecha_nacimiento') and data['fecha_nacimiento']>timezone.localdate():
        raise ValidationError({'fecha_nacimiento':'No puede ser una fecha futura.'})
    if pk:
        try: paciente=repo.locked_paciente(pk)
        except repo.Paciente.DoesNotExist: raise NotFound('Paciente inexistente.')
    else: paciente=repo.Paciente()
    return _guardar(actor,paciente,data,'paciente')

# Receptores (RF05, S4): solo se escribe el receptor; el paciente no se modifica.
def listar_receptores(paciente_id):
    obtener_paciente(paciente_id)
    return repo.receptores(paciente_id)

@transaction.atomic
def guardar_receptor(actor,paciente_id,data,pk=None):
    data=dict(data)
    data.pop('paciente',None)
    paciente=obtener_paciente(paciente_id)
    if pk:
        try: receptor=repo.locked_receptor(paciente_id,pk)
        except repo.Receptor.DoesNotExist: raise NotFound('Receptor inexistente.')
    else: receptor=repo.Receptor(paciente=paciente)
    return _guardar(actor,receptor,data,'receptor')

# Colaboradores (RF06)
def listar_colaboradores(): return repo.colaboradores()
def obtener_colaborador(pk):
    try: return repo.colaborador_by_id(pk)
    except repo.Colaborador.DoesNotExist: raise NotFound('Colaborador inexistente.')

# Un médico solo se modifica por sus propias operaciones (auditoría MEDICO_* y sus validaciones).
def _colaborador_bloqueado(pk):
    try: colaborador=repo.locked_colaborador(pk)
    except repo.Colaborador.DoesNotExist: raise NotFound('Colaborador inexistente.')
    if repo.es_medico(pk): raise ValidationError({'detail':'Es un médico: use las operaciones de médicos.'})
    return colaborador

@transaction.atomic
def guardar_colaborador(actor,data,pk=None):
    colaborador=_colaborador_bloqueado(pk) if pk else repo.Colaborador()
    return _guardar(actor,colaborador,dict(data),'colaborador')

@transaction.atomic
def desactivar_colaborador(actor,pk):
    return _guardar(actor,_colaborador_bloqueado(pk),{'activo':False},'colaborador','DESACTIVADO')

# Médicos (RF06): no hay borrado físico, se desactivan.
def listar_medicos(): return repo.medicos()
def obtener_medico(pk):
    try: return repo.medico_by_id(pk)
    except repo.Medico.DoesNotExist: raise NotFound('Médico inexistente.')

def _medico_bloqueado(pk):
    try: return repo.locked_medico(pk)
    except repo.Medico.DoesNotExist: raise NotFound('Médico inexistente.')

@transaction.atomic
def guardar_medico(actor,data,pk=None):
    medico=_medico_bloqueado(pk) if pk else repo.Medico()
    return _guardar(actor,medico,dict(data),'medico')

@transaction.atomic
def desactivar_medico(actor,pk):
    return _guardar(actor,_medico_bloqueado(pk),{'activo':False},'medico','DESACTIVADO')

# Contrato para Agenda: llamar dentro de la transacción de la reserva;
# el bloqueo impide desactivar al médico hasta que esa transacción termine.
@transaction.atomic
def medico_activo(medico_id):
    try: medico=repo.locked_medico(medico_id)
    except repo.Medico.DoesNotExist: raise ValidationError({'medico':'Médico inexistente.'})
    if not medico.activo: raise ValidationError({'medico':'El médico está inactivo y no puede recibir nuevas citas.'})
    return medico
