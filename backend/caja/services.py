import hashlib, json
from decimal import Decimal
from django.db import transaction, IntegrityError
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError, NotFound
from core import repositories as core_repo
from registros import services as registros
from . import repositories as repo
from .models import Comprobante, Movimiento

CERO=Decimal('0.00')

class Conflicto(APIException):
    status_code=status.HTTP_409_CONFLICT
    default_detail='La operación entra en conflicto con el estado actual.'
    default_code='conflicto'

# Plan de cuentas y reglas contables (RF02)
def listar_cuentas(): return repo.cuentas()
def obtener_cuenta(pk):
    try: return repo.cuenta_by_id(pk)
    except repo.CuentaContable.DoesNotExist: raise NotFound('Cuenta inexistente.')

def _guardar(obj,campo,mensaje):
    try:
        with transaction.atomic(): obj.save()
    except IntegrityError: raise ValidationError({campo:mensaje})

@transaction.atomic
def guardar_cuenta(actor,data,pk=None):
    if pk:
        try: cuenta=repo.locked_cuenta(pk)
        except repo.CuentaContable.DoesNotExist: raise NotFound('Cuenta inexistente.')
    else: cuenta=repo.CuentaContable()
    for campo,valor in data.items(): setattr(cuenta,campo,valor)
    _guardar(cuenta,'codigo','Ya existe una cuenta con ese código.')
    core_repo.audit(actor,'CUENTA_ACTUALIZADA' if pk else 'CUENTA_CREADA','cuenta_contable',cuenta.pk,{'campos':sorted(data.keys())})
    return cuenta

def listar_reglas(): return repo.reglas()

@transaction.atomic
def guardar_regla(actor,data,pk=None):
    if pk:
        try: regla=repo.locked_regla(pk)
        except repo.ReglaContable.DoesNotExist: raise NotFound('Regla inexistente.')
    else: regla=repo.ReglaContable()
    for campo,valor in data.items(): setattr(regla,campo,valor)
    if regla.cuenta_debe_id==regla.cuenta_haber_id:
        raise ValidationError({'cuenta_haber_id':'Las cuentas del debe y del haber deben ser distintas.'})
    if regla.activa and not (regla.cuenta_debe.activa and regla.cuenta_haber.activa):
        raise ValidationError({'detail':'Una regla activa requiere cuentas activas.'})
    if regla.cuenta_haber.tipo!='INGRESO':
        raise ValidationError({'cuenta_haber_id':'La cuenta del haber debe ser de tipo INGRESO.'})
    _guardar(regla,'concepto','Ya existe una regla para ese concepto y forma de pago.')
    core_repo.audit(actor,'REGLA_ACTUALIZADA' if pk else 'REGLA_CREADA','regla_contable',regla.pk,{'campos':sorted(data.keys())})
    return regla

# Comprobantes (RF17)
def _huella(data):
    canonico=[data['paciente_id'],data['receptor_id'],data['forma_pago'],
        [[d['concepto'],d.get('descripcion',''),str(d['valor'].quantize(CERO))] for d in data['detalles']]]
    return hashlib.sha256(json.dumps(canonico).encode()).hexdigest()

def _repetido(comprobante,huella):
    if comprobante.huella!=huella: raise Conflicto('La clave de idempotencia ya se usó con otros datos.')
    return comprobante,False

def crear_comprobante(actor,data):
    """Devuelve (comprobante, creado). Repetir la misma clave con los mismos datos no crea otro."""
    huella=_huella(data)
    existente=repo.comprobante_por_clave(data['clave_idempotencia'])
    if existente: return _repetido(existente,huella)
    try: return _nuevo_comprobante(actor,data,huella),True
    except IntegrityError:
        # Otra solicitud simultánea ganó con la misma clave.
        existente=repo.comprobante_por_clave(data['clave_idempotencia'])
        if not existente: raise
        return _repetido(existente,huella)

@transaction.atomic
def _nuevo_comprobante(actor,data,huella):
    try: paciente=registros.obtener_paciente(data['paciente_id'])
    except NotFound: raise ValidationError({'paciente_id':'Paciente inexistente.'})
    receptor=registros.listar_receptores(paciente.pk).filter(pk=data['receptor_id']).first()
    if receptor is None: raise ValidationError({'receptor_id':'El receptor no existe o no pertenece al paciente.'})
    detalles=[{'concepto':d['concepto'],'descripcion':d.get('descripcion') or d['concepto'],'valor':d['valor']} for d in data['detalles']]
    comprobante=repo.crear_comprobante(detalles,clave_idempotencia=data['clave_idempotencia'],huella=huella,
        paciente=paciente,receptor=receptor,paciente_nombres=paciente.nombres,receptor_razon_social=receptor.razon_social,
        receptor_identificacion=receptor.identificacion,receptor_direccion=receptor.direccion,forma_pago=data['forma_pago'],
        total=sum((d['valor'] for d in detalles),CERO),creado_por=actor)
    core_repo.audit(actor,'COMPROBANTE_CREADO','comprobante',comprobante.pk,{'total':str(comprobante.total)})
    return repo.comprobante_by_id(comprobante.pk)

def obtener_comprobante(pk):
    try: return repo.comprobante_by_id(pk)
    except repo.Comprobante.DoesNotExist: raise NotFound('Comprobante inexistente.')

def _bloqueado(pk):
    try: return repo.locked_comprobante(pk)
    except repo.Comprobante.DoesNotExist: raise NotFound('Comprobante inexistente.')

def _registrar(actor,comprobante,tipo,fecha,glosa,lineas,original=None):
    """Crea movimiento y asiento. Debe llamarse dentro de una transacción."""
    debe=sum((l['debe'] for l in lineas),CERO); haber=sum((l['haber'] for l in lineas),CERO)
    if debe!=haber or debe!=comprobante.total: raise ValidationError({'detail':'El asiento no está cuadrado.'})
    movimiento=repo.crear_movimiento(comprobante=comprobante,tipo=tipo,forma_pago=comprobante.forma_pago,
        valor=comprobante.total,fecha=fecha,creado_por=actor)
    repo.crear_asiento(lineas,movimiento=movimiento,fecha=fecha,glosa=glosa,original=original)

# Confirmación: movimiento de caja y asiento (RF18, RF19, RNF07)
@transaction.atomic
def confirmar_comprobante(actor,pk):
    comprobante=_bloqueado(pk)
    if comprobante.estado==Comprobante.Estado.CONFIRMADO: return obtener_comprobante(pk)
    if comprobante.estado==Comprobante.Estado.ANULADO: raise Conflicto('El comprobante está anulado.')
    detalles=repo.detalles(comprobante)
    reglas=repo.reglas_vigentes(comprobante.forma_pago,[d.concepto for d in detalles])
    faltan=sorted({d.concepto for d in detalles}-set(reglas))
    if faltan:
        raise ValidationError({'regla':f"No hay regla contable válida para {comprobante.forma_pago}: {', '.join(faltan)}."})
    lineas=[]
    for d in detalles:
        lineas.append({'cuenta':reglas[d.concepto].cuenta_debe,'debe':d.valor,'haber':CERO})
        lineas.append({'cuenta':reglas[d.concepto].cuenta_haber,'debe':CERO,'haber':d.valor})
    comprobante.estado=Comprobante.Estado.CONFIRMADO
    comprobante.fecha=timezone.localdate()
    comprobante.save(update_fields=['estado','fecha'])
    _registrar(actor,comprobante,Movimiento.Tipo.INGRESO,comprobante.fecha,f'Ingreso {comprobante.numero}',lineas)
    core_repo.audit(actor,'COMPROBANTE_CONFIRMADO','comprobante',comprobante.pk,{'total':str(comprobante.total)})
    return obtener_comprobante(pk)

# Reverso (RF20): el original se conserva y se compensa con un asiento inverso.
@transaction.atomic
def reversar_comprobante(actor,pk,motivo):
    comprobante=_bloqueado(pk)
    if comprobante.estado==Comprobante.Estado.ANULADO: raise Conflicto('El comprobante ya fue reversado.')
    if comprobante.estado!=Comprobante.Estado.CONFIRMADO: raise Conflicto('Solo se reversa un comprobante confirmado.')
    original=repo.asiento_de(comprobante,Movimiento.Tipo.INGRESO)
    lineas=[{'cuenta_id':l.cuenta_id,'debe':l.haber,'haber':l.debe} for l in repo.lineas(original)]
    comprobante.estado=Comprobante.Estado.ANULADO
    comprobante.motivo_anulacion=motivo
    comprobante.save(update_fields=['estado','motivo_anulacion'])
    _registrar(actor,comprobante,Movimiento.Tipo.REVERSO,timezone.localdate(),f'Reverso {comprobante.numero}: {motivo}'[:300],lineas,original)
    core_repo.audit(actor,'COMPROBANTE_REVERSADO','comprobante',comprobante.pk,{'motivo':motivo,'total':str(comprobante.total)})
    return obtener_comprobante(pk)

# Consultas y reportes (RF21, RF23). Los rangos de fecha son inclusivos.
def _rango(queryset,filtros):
    if filtros.get('desde'): queryset=queryset.filter(fecha__gte=filtros['desde'])
    if filtros.get('hasta'): queryset=queryset.filter(fecha__lte=filtros['hasta'])
    return queryset

def listar_comprobantes(filtros):
    queryset=_rango(repo.comprobantes(),filtros)
    for campo in ['estado','forma_pago','paciente_id']:
        if filtros.get(campo): queryset=queryset.filter(**{campo:filtros[campo]})
    return queryset

def listar_movimientos(filtros):
    queryset=_rango(repo.movimientos(),filtros)
    if filtros.get('forma_pago'): queryset=queryset.filter(forma_pago=filtros['forma_pago'])
    return queryset

def libro_diario(filtros):
    queryset=_rango(repo.asientos(),filtros)
    lineas=repo.lineas_de(queryset)
    return {'total_debe':repo.sumar(lineas,'debe') or CERO,'total_haber':repo.sumar(lineas,'haber') or CERO,
        'asientos':[{'id':a.pk,'fecha':a.fecha,'glosa':a.glosa,'comprobante_id':a.movimiento.comprobante_id,
            'tipo':a.movimiento.tipo,'asiento_original_id':a.original_id,
            'lineas':[{'cuenta_codigo':l.cuenta.codigo,'cuenta_nombre':l.cuenta.nombre,'debe':l.debe,'haber':l.haber} for l in a.lineas.all()]}
            for a in queryset]}

def _totales(movimientos):
    ingresos=repo.sumar(movimientos.filter(tipo=Movimiento.Tipo.INGRESO),'valor') or CERO
    reversos=repo.sumar(movimientos.filter(tipo=Movimiento.Tipo.REVERSO),'valor') or CERO
    return {'ingresos':ingresos,'reversos':reversos,'neto':ingresos-reversos}

def resumen(filtros):
    movimientos=listar_movimientos(filtros)
    formas=sorted(set(movimientos.order_by().values_list('forma_pago',flat=True)))
    return {**_totales(movimientos),'por_forma_pago':[{'forma_pago':f,**_totales(movimientos.filter(forma_pago=f))} for f in formas]}

def reporte_comprobantes(filtros):
    """Datos del PDF: comprobantes emitidos. El total neto excluye los anulados."""
    comprobantes=list(listar_comprobantes(filtros).exclude(estado=Comprobante.Estado.BORRADOR))
    def total(*estados): return sum((c.total for c in comprobantes if c.estado in estados),CERO)
    confirmado,anulado=Comprobante.Estado.CONFIRMADO,Comprobante.Estado.ANULADO
    return {'comprobantes':comprobantes,'total_emitido':total(confirmado,anulado),'total_anulado':total(anulado),'total_neto':total(confirmado)}
