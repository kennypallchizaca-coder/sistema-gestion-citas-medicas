from decimal import Decimal
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from .models import CuentaContable, Comprobante, Movimiento, FormaPago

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
    nombre=serializers.CharField(max_length=150,required=False)
    activa=serializers.BooleanField(required=False)

class ReglaInput(serializers.Serializer):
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
    valor=serializers.DecimalField(max_digits=10,decimal_places=2,min_value=Decimal('0.01'))

class ComprobanteInput(serializers.Serializer):
    clave_idempotencia=serializers.CharField(max_length=64)
    paciente_id=serializers.IntegerField(min_value=1)
    receptor_id=serializers.IntegerField(min_value=1)
    forma_pago=serializers.ChoiceField(choices=FormaPago.choices)
    detalles=DetalleInput(many=True,allow_empty=False,max_length=50)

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

class FiltroComprobantes(FiltroMovimientos):
    estado=serializers.ChoiceField(choices=Comprobante.Estado.choices,required=False)
    paciente_id=serializers.IntegerField(required=False,min_value=1)

# Salida
class CuentaOutput(serializers.Serializer):
    id=serializers.IntegerField()
    codigo=serializers.CharField()
    nombre=serializers.CharField()
    tipo=serializers.CharField()
    activa=serializers.BooleanField()

class ReglaOutput(serializers.Serializer):
    id=serializers.IntegerField()
    concepto=serializers.CharField()
    forma_pago=serializers.CharField()
    descripcion=serializers.CharField()
    cuenta_debe_id=serializers.IntegerField()
    cuenta_haber_id=serializers.IntegerField()
    activa=serializers.BooleanField()

class DetalleOutput(serializers.Serializer):
    concepto=serializers.CharField()
    descripcion=serializers.CharField()
    valor=_dinero()

class ComprobanteOutput(serializers.Serializer):
    id=serializers.IntegerField()
    numero=serializers.CharField()
    paciente_id=serializers.IntegerField()
    paciente_nombres=serializers.CharField()
    receptor_id=serializers.IntegerField()
    receptor_razon_social=serializers.CharField()
    receptor_identificacion=serializers.CharField()
    receptor_direccion=serializers.CharField()
    forma_pago=serializers.CharField()
    total=_dinero()
    estado=serializers.CharField()
    fecha=serializers.DateField(allow_null=True)
    motivo_anulacion=serializers.CharField()
    detalles=serializers.SerializerMethodField()
    @extend_schema_field(DetalleOutput(many=True))
    def get_detalles(self,obj): return DetalleOutput(obj.detalles.all(),many=True).data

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
    total_debe=_dinero()
    total_haber=_dinero()
    asientos=AsientoOutput(many=True)

class TotalFormaPago(serializers.Serializer):
    forma_pago=serializers.CharField()
    ingresos=_dinero()
    reversos=_dinero()
    neto=_dinero()

class ResumenOutput(serializers.Serializer):
    ingresos=_dinero()
    reversos=_dinero()
    neto=_dinero()
    por_forma_pago=TotalFormaPago(many=True)
