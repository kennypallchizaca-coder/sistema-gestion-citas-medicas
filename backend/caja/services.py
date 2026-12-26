import hashlib, json
from zoneinfo import ZoneInfo
from decimal import Decimal
from django.db import transaction, IntegrityError
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError, NotFound
from core import repositories as core_repo
from registros import services as registros
from . import repositories as repo
from .models import Comprobante, Movimiento, TipoOperacion

CERO=Decimal('0.00')

def _fecha_negocio():
    return timezone.localdate(timezone=ZoneInfo(core_repo.parameter().timezone_name))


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
    if pk:
        cambia_tipo=data.get('tipo',cuenta.tipo)!=cuenta.tipo
        desactiva=data.get('activa') is False
        if (cambia_tipo or desactiva) and repo.cuenta_en_regla_activa(cuenta.pk):
            raise Conflicto('No se puede cambiar el tipo ni desactivar una cuenta usada por una regla activa.')
        if cambia_tipo and repo.cuenta_con_asiento(cuenta.pk):
            raise Conflicto('No se puede cambiar el tipo de una cuenta que ya figura en un asiento.')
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
    cuentas=repo.cuentas_bloqueadas([regla.cuenta_debe_id,regla.cuenta_haber_id])
    debe=cuentas[regla.cuenta_debe_id]; haber=cuentas[regla.cuenta_haber_id]
    if regla.activa and not (debe.activa and haber.activa):
        raise ValidationError({'detail':'Una regla activa requiere cuentas activas.'})
    problema=_validar_pareja_contable(regla.tipo,debe,haber)
    if problema: raise ValidationError(problema)
    _guardar(regla,'concepto','Ya existe una regla para ese tipo, concepto y forma de pago.')
    core_repo.audit(actor,'REGLA_ACTUALIZADA' if pk else 'REGLA_CREADA','regla_contable',regla.pk,{'campos':sorted(data.keys())})
    return regla

def _validar_pareja_contable(tipo,debe,haber):
    """Devuelve None si la pareja es válida, o el campo que incumple.

    >>> from types import SimpleNamespace as C
    >>> _validar_pareja_contable('INGRESO', C(tipo='ACTIVO'), C(tipo='INGRESO')) is None
    True
    >>> _validar_pareja_contable('EGRESO', C(tipo='GASTO'), C(tipo='ACTIVO')) is None
    True
    >>> sorted(_validar_pareja_contable('INGRESO', C(tipo='ACTIVO'), C(tipo='GASTO')))
    ['cuenta_haber_id']
    >>> sorted(_validar_pareja_contable('EGRESO', C(tipo='ACTIVO'), C(tipo='ACTIVO')))
    ['cuenta_debe_id']
    """
    if tipo==TipoOperacion.INGRESO:
        clases=('ACTIVO','INGRESO')
    else:
        clases=('GASTO','ACTIVO')
    if haber.tipo!=clases[1]:
        return {'cuenta_haber_id':f'La cuenta del haber debe ser de tipo {clases[1]}.'}
    if debe.tipo!=clases[0]:
        return {'cuenta_debe_id':f'La cuenta del debe debe ser de tipo {clases[0]}.'}

# Comprobantes (RF17)
def _huella(data,tipo):
    detalles=[]
    for d in data['detalles']:
        detalle=[d['concepto'],d.get('descripcion',''),str(d['valor'].quantize(CERO))]
        if d['cantidad']!=1: detalle.extend([d['cantidad'],str(d['precio_unitario'].quantize(CERO))])
        detalles.append(detalle)
    # Conserva la huella histórica de ingresos cargados con un importe único por línea.
    if tipo==TipoOperacion.INGRESO:
        canonico=[data['paciente_id'],data['receptor_id'],data['forma_pago'],detalles]
    else:
        canonico=[tipo,data['beneficiario'],data['forma_pago'],detalles]
    return hashlib.sha256(json.dumps(canonico).encode()).hexdigest()

def _repetido(comprobante,huella):
    if comprobante.huella!=huella: raise Conflicto('La clave de idempotencia ya se usó con otros datos.')
    return comprobante,False

def crear_comprobante(actor,data,tipo=TipoOperacion.INGRESO):
    """Devuelve (comprobante, creado). Repetir la misma clave con los mismos datos no crea otro."""
    huella=_huella(data,tipo)
    existente=repo.comprobante_por_clave(data['clave_idempotencia'])
    if existente: return _repetido(existente,huella)
    try: return _nuevo_comprobante(actor,data,huella,tipo),True
    except IntegrityError:
        # Otra solicitud simultánea ganó con la misma clave.
        existente=repo.comprobante_por_clave(data['clave_idempotencia'])
        if not existente: raise
        return _repetido(existente,huella)

@transaction.atomic
def _nuevo_comprobante(actor,data,huella,tipo):
    # Serializa el primer registro con los cambios de moneda.
    core_repo.lock_parameter()
    partes={'paciente_nombres':'','receptor_razon_social':'','receptor_identificacion':'','receptor_direccion':''}
    if tipo==TipoOperacion.INGRESO:
        try: paciente=registros.obtener_paciente(data['paciente_id'])
        except NotFound: raise ValidationError({'paciente_id':'Paciente inexistente.'})
        receptor=registros.listar_receptores(paciente.pk).filter(pk=data['receptor_id']).first()
        if receptor is None: raise ValidationError({'receptor_id':'El receptor no existe o no pertenece al paciente.'})
        partes.update(paciente=paciente,receptor=receptor,paciente_nombres=paciente.nombres,
            receptor_razon_social=receptor.razon_social,receptor_identificacion=receptor.identificacion,
            receptor_direccion=receptor.direccion)
    else: partes['beneficiario']=data['beneficiario']
    detalles=[{**d,'descripcion':d.get('descripcion') or d['concepto']} for d in data['detalles']]
    comprobante=repo.crear_comprobante(detalles,clave_idempotencia=data['clave_idempotencia'],huella=huella,
        tipo=tipo,forma_pago=data['forma_pago'],total=sum((d['valor'] for d in detalles),CERO),creado_por=actor,**partes)
    _auditar_comprobante(actor,comprobante,'CREADO')
    return obtener_comprobante(comprobante.pk,tipo)

def _auditar_comprobante(actor,comprobante,event,**detalles):
    entidad='egreso' if comprobante.tipo==TipoOperacion.EGRESO else 'comprobante'
    core_repo.audit(actor,f'{entidad.upper()}_{event}',entidad,comprobante.pk,{'total':str(comprobante.total),**detalles})

def _validar_tipo(comprobante,tipo):
    if comprobante.tipo!=tipo: raise NotFound('Comprobante inexistente.')
    return comprobante

def obtener_comprobante(pk,tipo=TipoOperacion.INGRESO):
    try: return _validar_tipo(repo.comprobante_by_id(pk),tipo)
    except repo.Comprobante.DoesNotExist: raise NotFound('Comprobante inexistente.')

def _bloqueado(pk,tipo):
    try: return _validar_tipo(repo.locked_comprobante(pk),tipo)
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
def confirmar_comprobante(actor,pk,tipo=TipoOperacion.INGRESO):
    comprobante=_bloqueado(pk,tipo)
    if comprobante.estado==Comprobante.Estado.CONFIRMADO: return obtener_comprobante(pk,tipo)
    if comprobante.estado==Comprobante.Estado.ANULADO: raise Conflicto('El comprobante está anulado.')
    detalles=repo.detalles(comprobante)
    reglas=repo.reglas_vigentes(comprobante.forma_pago,[d.concepto for d in detalles],tipo)
    # Orden: operación -> reglas -> cuentas ordenadas por PK. FOR NO KEY UPDATE
    # serializa cambios de clasificación sin estorbar las referencias de los reversos.
    cuentas=repo.cuentas_bloqueadas({pk for r in reglas.values() for pk in (r.cuenta_debe_id,r.cuenta_haber_id)})
    validas={}
    for concepto,r in reglas.items():
        debe,haber=cuentas[r.cuenta_debe_id],cuentas[r.cuenta_haber_id]
        if debe.activa and haber.activa and not _validar_pareja_contable(tipo,debe,haber):
            validas[concepto]=(debe,haber)
    faltan=sorted({d.concepto for d in detalles}-set(validas))
    if faltan:
        raise ValidationError({'regla':f"No hay regla contable válida para {comprobante.forma_pago}: {', '.join(faltan)}."})
    lineas=[]
    for d in detalles:
        debe,haber=validas[d.concepto]
        lineas.append({'cuenta':debe,'debe':d.valor,'haber':CERO})
        lineas.append({'cuenta':haber,'debe':CERO,'haber':d.valor})
    comprobante.estado=Comprobante.Estado.CONFIRMADO
    comprobante.fecha=_fecha_negocio()
    comprobante.save(update_fields=['estado','fecha'])
    _registrar(actor,comprobante,tipo,comprobante.fecha,f'{tipo.title()} {comprobante.numero}',lineas)
    _auditar_comprobante(actor,comprobante,'CONFIRMADO')
    return obtener_comprobante(pk,tipo)

# Reverso (RF20): el original se conserva y se compensa con un asiento inverso.
@transaction.atomic
def reversar_comprobante(actor,pk,motivo,tipo=TipoOperacion.INGRESO):
    comprobante=_bloqueado(pk,tipo)
    if comprobante.estado==Comprobante.Estado.ANULADO: raise Conflicto('El comprobante ya fue reversado.')
    if comprobante.estado!=Comprobante.Estado.CONFIRMADO: raise Conflicto('Solo se reversa un comprobante confirmado.')
    original=repo.asiento_de(comprobante,tipo)
    lineas=[{'cuenta_id':l.cuenta_id,'debe':l.haber,'haber':l.debe} for l in repo.lineas(original)]
    comprobante.estado=Comprobante.Estado.ANULADO
    comprobante.motivo_anulacion=motivo
    comprobante.save(update_fields=['estado','motivo_anulacion'])
    _registrar(actor,comprobante,Movimiento.Tipo.REVERSO,_fecha_negocio(),f'Reverso {comprobante.numero}: {motivo}'[:300],lineas,original)
    _auditar_comprobante(actor,comprobante,'REVERSADO',motivo=motivo)
    return obtener_comprobante(pk,tipo)

# Consultas y reportes (RF21, RF23). Los rangos de fecha son inclusivos.
def _rango(queryset,filtros):
    if filtros.get('desde'): queryset=queryset.filter(fecha__gte=filtros['desde'])
    if filtros.get('hasta'): queryset=queryset.filter(fecha__lte=filtros['hasta'])
    return queryset

def listar_comprobantes(filtros,tipo=TipoOperacion.INGRESO):
    queryset=_rango(repo.comprobantes().filter(tipo=tipo),filtros)
    for campo in ['estado','forma_pago','paciente_id']:
        if filtros.get(campo): queryset=queryset.filter(**{campo:filtros[campo]})
    return queryset

def listar_movimientos(filtros):
    queryset=_rango(repo.movimientos(),filtros)
    if filtros.get('forma_pago'): queryset=queryset.filter(forma_pago=filtros['forma_pago'])
    return queryset

def libro_diario(filtros):
    filas=repo.filas_libro_diario(_rango(repo.asientos(),filtros))
    asientos={}
    total_debe=total_haber=CERO
    for f in filas:
        asiento=asientos.setdefault(f['id'],{
            'id':f['id'],'fecha':f['fecha'],'glosa':f['glosa'],
            'comprobante_id':f['movimiento__comprobante_id'],'tipo':f['movimiento__tipo'],
            'asiento_original_id':f['original_id'],'lineas':[],
        })
        if f['lineas__id'] is not None:
            asiento['lineas'].append({
                'cuenta_codigo':f['lineas__cuenta__codigo'],'cuenta_nombre':f['lineas__cuenta__nombre'],
                'debe':f['lineas__debe'],'haber':f['lineas__haber'],
            })
            total_debe+=f['lineas__debe']
            total_haber+=f['lineas__haber']
    return {'moneda':core_repo.parameter().currency,'total_debe':total_debe,'total_haber':total_haber,
        'asientos':list(asientos.values())}

def resumen(filtros):
    por_forma_pago=list(repo.totales_por_forma_pago(listar_movimientos(filtros)))
    campos=('ingresos','egresos','reversos','reversos_egresos')
    totales={campo:CERO for campo in (*campos,'neto')}
    for grupo in por_forma_pago:
        grupo['neto']=grupo['ingresos']-grupo['reversos']-grupo['egresos']+grupo['reversos_egresos']
        for campo in totales: totales[campo]+=grupo[campo]
    return {**totales,'moneda':core_repo.parameter().currency,'por_forma_pago':por_forma_pago}

def reporte_comprobantes(filtros):
    """Filas idénticas al listado sin paginar; los borradores y anulados no suman al neto."""
    comprobantes=list(listar_comprobantes(filtros))
    def total(*estados): return sum((c.total for c in comprobantes if c.estado in estados),CERO)
    confirmado,anulado=Comprobante.Estado.CONFIRMADO,Comprobante.Estado.ANULADO
    parametros=core_repo.parameter()
    return {'moneda':parametros.currency,'zona':parametros.timezone_name,'comprobantes':comprobantes,'total_emitido':total(confirmado,anulado),'total_anulado':total(anulado),'total_neto':total(confirmado)}

def auditar_exportacion_comprobantes(actor,filtros,cantidad):
    # No guarda nombres, identificaciones, importes ni el filtro de paciente.
    permitidos={k:str(v) for k,v in filtros.items() if k in {'desde','hasta','estado','forma_pago'}}
    if 'paciente_id' in filtros: permitidos['por_paciente']=True
    core_repo.audit(actor,'COMPROBANTES_PDF_EXPORTADO','reporte','comprobantes',
        {'filtros':permitidos,'cantidad':cantidad})
