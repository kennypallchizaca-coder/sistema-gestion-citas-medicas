from django.db.models import Q, Sum
from .models import CuentaContable, ReglaContable, Comprobante, DetalleComprobante, Movimiento, Asiento, LineaAsiento, TipoOperacion

def cuentas(): return CuentaContable.objects.order_by('codigo')
def cuenta_by_id(pk): return cuentas().get(pk=pk)
def locked_cuenta(pk): return CuentaContable.objects.select_for_update(no_key=True).get(pk=pk)

def cuenta_en_regla_activa(pk):
    return ReglaContable.objects.filter(Q(cuenta_debe_id=pk)|Q(cuenta_haber_id=pk),activa=True).exists()

def cuenta_con_asiento(pk):
    return LineaAsiento.objects.filter(cuenta_id=pk).exists()

def cuentas_bloqueadas(ids):
    return {c.pk:c for c in CuentaContable.objects.select_for_update(no_key=True).filter(pk__in=ids).order_by('pk')}

def reglas(): return ReglaContable.objects.select_related('cuenta_debe','cuenta_haber').order_by('concepto','forma_pago','tipo')
def locked_regla(pk): return ReglaContable.objects.select_for_update().get(pk=pk)
def reglas_vigentes(forma_pago,conceptos,tipo):
    qs=reglas().select_for_update(of=('self',)).filter(tipo=tipo,forma_pago=forma_pago,concepto__in=conceptos,activa=True,cuenta_debe__activa=True,cuenta_haber__activa=True)
    return {r.concepto:r for r in qs}

def existen_comprobantes(): return Comprobante.objects.exists()

def comprobantes(): return Comprobante.objects.prefetch_related('detalles').order_by('id')
def comprobante_by_id(pk): return comprobantes().get(pk=pk)
def comprobante_por_clave(clave): return comprobantes().filter(clave_idempotencia=clave).first()
def locked_comprobante(pk): return Comprobante.objects.select_for_update().get(pk=pk)
def crear_comprobante(detalles,**campos):
    comprobante=Comprobante.objects.create(**campos)
    DetalleComprobante.objects.bulk_create([DetalleComprobante(comprobante=comprobante,**d) for d in detalles])
    return comprobante
def detalles(comprobante): return list(DetalleComprobante.objects.filter(comprobante=comprobante).order_by('id'))

def movimientos(): return Movimiento.objects.order_by('id')
def crear_movimiento(**campos): return Movimiento.objects.create(**campos)

def asiento_de(comprobante,tipo): return Asiento.objects.get(movimiento__comprobante=comprobante,movimiento__tipo=tipo)
def lineas(asiento): return list(LineaAsiento.objects.filter(asiento=asiento).order_by('id'))
def crear_asiento(lineas,**campos):
    asiento=Asiento.objects.create(**campos)
    LineaAsiento.objects.bulk_create([LineaAsiento(asiento=asiento,**l) for l in lineas])
    return asiento
def asientos(): return Asiento.objects.all()

def filas_libro_diario(asientos_qs):
    return asientos_qs.order_by('fecha','id','lineas__id').values(
        'id','fecha','glosa','movimiento__comprobante_id','movimiento__tipo','original_id',
        'lineas__id','lineas__cuenta__codigo','lineas__cuenta__nombre','lineas__debe','lineas__haber',
    )

def totales_por_forma_pago(movimientos_qs):
    return movimientos_qs.order_by('forma_pago').values('forma_pago').annotate(
        ingresos=Sum('valor',filter=Q(tipo=Movimiento.Tipo.INGRESO),default=0),
        egresos=Sum('valor',filter=Q(tipo=Movimiento.Tipo.EGRESO),default=0),
        reversos=Sum('valor',filter=Q(tipo=Movimiento.Tipo.REVERSO,comprobante__tipo=TipoOperacion.INGRESO),default=0),
        reversos_egresos=Sum('valor',filter=Q(tipo=Movimiento.Tipo.REVERSO,comprobante__tipo=TipoOperacion.EGRESO),default=0),
    )
