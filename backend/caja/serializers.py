from decimal import Decimal
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from .models import CuentaContable, Comprobante, Movimiento, FormaPago, TipoOperacion

def _dinero(): return serializers.DecimalField(max_digits=14,decimal_places=2)

class _Concepto(serializers.CharField):
    def to_internal_value(self,data): return super().to_internal_value(data).upper()

def _cuenta(origen,**extra): return serializers.PrimaryKeyRelatedField(source=origen,queryset=CuentaContable.objects.all(),**extra)

# Entrada
class CuentaInput(serializers.Serializer):
    codigo=serializers.RegexField(r'^[0-9]+(\.[0-9]+)*$',max_length=20)
    nombre=serializers.CharField(max_length=150)
    tipo=serializers.ChoiceField(choices=CuentaContable.Tipo.choices)

class CuentaCambio(serializers.Serializer):
    tipo=serializers.ChoiceField(choices=CuentaContable.Tipo.choices,required=False)
    nombre=serializers.CharField(max_length=150,required=False)
    activa=serializers.BooleanField(required=False)

class ReglaInput(serializers.Serializer):
    tipo=serializers.ChoiceField(choices=TipoOperacion.choices,default=TipoOperacion.INGRESO)
    concepto=_Concepto(max_length=30)
    forma_pago=serializers.ChoiceField(choices=FormaPago.choices)
    descripcion=serializers.CharField(max_length=200)
    cuenta_debe_id=_cuenta('cuenta_debe')
    cuenta_haber_id=_cuenta('cuenta_haber')

class ReglaCambio(serializers.Serializer):
    descripcion=serializers.CharField(max_length=200,required=False)
    cuenta_debe_id=_cuenta('cuenta_debe',required=False)
    cuenta_haber_id=_cuenta('cuenta_haber',required=False)
    activa=serializers.BooleanField(required=False)

class DetalleInput(serializers.Serializer):
    concepto=_Concepto(max_length=30)
    descripcion=serializers.CharField(max_length=200,required=False,allow_blank=True)
    cantidad=serializers.IntegerField(min_value=1,max_value=2147483647,required=False)
    precio_unitario=serializers.DecimalField(max_digits=12,decimal_places=2,min_value=Decimal('0.01'),required=False)
    valor=serializers.DecimalField(max_digits=12,decimal_places=2,min_value=Decimal('0.01'),required=False,
        help_text='Compatibilidad: si se envía solo valor, equivale a cantidad 1.')

    def validate(self,data):
        cantidad=data.get('cantidad'); precio=data.get('precio_unitario'); valor=data.get('valor')
        if cantidad is None and precio is None and valor is not None:
            data.update(cantidad=1,precio_unitario=valor)
        elif cantidad is None or precio is None:
            raise serializers.ValidationError('Envíe cantidad y precio_unitario.')
        else:
            importe=cantidad*precio
            if valor is not None and valor!=importe:
                raise serializers.ValidationError({'valor':'El importe debe coincidir con cantidad por precio unitario.'})
            data['valor']=importe
        return data

class _OperacionInput(serializers.Serializer):
    clave_idempotencia=serializers.CharField(max_length=64)
    forma_pago=serializers.ChoiceField(choices=FormaPago.choices)
    detalles=DetalleInput(many=True,allow_empty=False,max_length=50)

    def validate_detalles(self,detalles):
        if sum(d['valor'] for d in detalles)>Decimal('9999999999.99'):
            raise serializers.ValidationError('El total supera el importe máximo permitido.')
        return detalles

class ComprobanteInput(_OperacionInput):
    paciente_id=serializers.IntegerField(min_value=1)
    receptor_id=serializers.IntegerField(min_value=1)

class EgresoInput(_OperacionInput):
    beneficiario=serializers.CharField(max_length=200)

class ReversoInput(serializers.Serializer):
    motivo=serializers.CharField(max_length=255)

class FiltroFechas(serializers.Serializer):
    desde=serializers.DateField(required=False)
    hasta=serializers.DateField(required=False)
    def validate(self,data):
        if data.get('desde') and data.get('hasta') and data['desde']>data['hasta']:
            raise serializers.ValidationError('El rango de fechas está invertido.')
        return data

class FiltroMovimientos(FiltroFechas):
    forma_pago=serializers.ChoiceField(choices=FormaPago.choices,required=False)

class FiltroOperaciones(FiltroMovimientos):
    estado=serializers.ChoiceField(choices=Comprobante.Estado.choices,required=False)

class FiltroComprobantes(FiltroOperaciones):
    paciente_id=serializers.IntegerField(required=False,min_value=1)

# Salida
class CuentaOutput(serializers.Serializer):
    id=serializers.IntegerField()
    codigo=serializers.CharField()
    nombre=serializers.CharField()
    tipo=serializers.CharField()
    activa=serializers.BooleanField()

class ReglaOutput(serializers.Serializer):
    tipo=serializers.CharField()
    id=serializers.IntegerField()
    concepto=serializers.CharField()
    forma_pago=serializers.CharField()
    descripcion=serializers.CharField()
    cuenta_debe_id=serializers.IntegerField()
    cuenta_haber_id=serializers.IntegerField()
    activa=serializers.BooleanField()

class DetalleOutput(serializers.Serializer):
    cantidad=serializers.IntegerField()
    precio_unitario=_dinero()
    concepto=serializers.CharField()
    descripcion=serializers.CharField()
    valor=_dinero()

class _OperacionOutput(serializers.Serializer):
    id=serializers.IntegerField()
    numero=serializers.CharField()
    forma_pago=serializers.CharField()
    total=_dinero()
    estado=serializers.CharField()
    fecha=serializers.DateField(allow_null=True)
    motivo_anulacion=serializers.CharField()
    detalles=serializers.SerializerMethodField()
    @extend_schema_field(DetalleOutput(many=True))
    def get_detalles(self,obj): return DetalleOutput(obj.detalles.all(),many=True).data

class ComprobanteOutput(_OperacionOutput):
    paciente_id=serializers.IntegerField()
    paciente_nombres=serializers.CharField()
    receptor_id=serializers.IntegerField()
    receptor_razon_social=serializers.CharField()
    receptor_identificacion=serializers.CharField()
    receptor_direccion=serializers.CharField()

class EgresoOutput(_OperacionOutput):
    beneficiario=serializers.CharField()

class MovimientoOutput(serializers.Serializer):
    id=serializers.IntegerField()
    comprobante_id=serializers.IntegerField()
    tipo=serializers.CharField()
    forma_pago=serializers.CharField()
    valor=_dinero()
    fecha=serializers.DateField()

class LineaOutput(serializers.Serializer):
    cuenta_codigo=serializers.CharField()
    cuenta_nombre=serializers.CharField()
    debe=_dinero()
    haber=_dinero()

class AsientoOutput(serializers.Serializer):
    id=serializers.IntegerField()
    fecha=serializers.DateField()
    glosa=serializers.CharField()
    comprobante_id=serializers.IntegerField()
    tipo=serializers.CharField()
    asiento_original_id=serializers.IntegerField(allow_null=True)
    lineas=LineaOutput(many=True)

class LibroDiarioOutput(serializers.Serializer):
    moneda=serializers.CharField()
    total_debe=_dinero()
    total_haber=_dinero()
    asientos=AsientoOutput(many=True)

class _Totales(serializers.Serializer):
    ingresos=_dinero()
    egresos=_dinero()
    reversos=_dinero()
    reversos_egresos=_dinero()
    neto=_dinero()

class TotalFormaPago(_Totales):
    forma_pago=serializers.CharField()

class ResumenOutput(_Totales):
    moneda=serializers.CharField()
    por_forma_pago=TotalFormaPago(many=True)
