from django.db import models
from django.conf import settings

def _dinero(**extra): return models.DecimalField(max_digits=12,decimal_places=2,**extra)

class FormaPago(models.TextChoices):
    EFECTIVO='EFECTIVO','Efectivo'
    TRANSFERENCIA='TRANSFERENCIA','Transferencia'
    TARJETA='TARJETA','Tarjeta'

class CuentaContable(models.Model):
    class Tipo(models.TextChoices):
        ACTIVO='ACTIVO','Activo'
        PASIVO='PASIVO','Pasivo'
        PATRIMONIO='PATRIMONIO','Patrimonio'
        INGRESO='INGRESO','Ingreso'
        GASTO='GASTO','Gasto'
    codigo=models.CharField(max_length=20,unique=True)
    nombre=models.CharField(max_length=150)
    tipo=models.CharField(max_length=12,choices=Tipo.choices)
    activa=models.BooleanField(default=True)

class TipoOperacion(models.TextChoices):
    INGRESO='INGRESO','Ingreso'
    EGRESO='EGRESO','Egreso'

class ReglaContable(models.Model):
    tipo=models.CharField(max_length=8,choices=TipoOperacion.choices,default=TipoOperacion.INGRESO)
    concepto=models.CharField(max_length=30)
    forma_pago=models.CharField(max_length=16,choices=FormaPago.choices)
    descripcion=models.CharField(max_length=200)
    cuenta_debe=models.ForeignKey(CuentaContable,on_delete=models.PROTECT,related_name='+')
    cuenta_haber=models.ForeignKey(CuentaContable,on_delete=models.PROTECT,related_name='+')
    activa=models.BooleanField(default=True)
    class Meta:
        constraints=[
            models.UniqueConstraint(fields=['tipo','concepto','forma_pago'],name='regla_concepto_forma_unica'),
            models.CheckConstraint(condition=~models.Q(cuenta_debe=models.F('cuenta_haber')),name='regla_cuentas_distintas'),
        ]

class Comprobante(models.Model):
    class Estado(models.TextChoices):
        BORRADOR='BORRADOR','Borrador'
        CONFIRMADO='CONFIRMADO','Confirmado'
        ANULADO='ANULADO','Anulado'
    tipo=models.CharField(max_length=8,choices=TipoOperacion.choices,default=TipoOperacion.INGRESO)
    beneficiario=models.CharField(max_length=200,blank=True)
    clave_idempotencia=models.CharField(max_length=64,unique=True)
    huella=models.CharField(max_length=64)
    paciente=models.ForeignKey('registros.Paciente',on_delete=models.PROTECT,related_name='comprobantes',null=True,blank=True)
    receptor=models.ForeignKey('registros.Receptor',on_delete=models.PROTECT,related_name='comprobantes',null=True,blank=True)
    # Copia de los datos al emitir: registros permite corregirlos después.
    paciente_nombres=models.CharField(max_length=150)
    receptor_razon_social=models.CharField(max_length=200)
    receptor_identificacion=models.CharField(max_length=20)
    receptor_direccion=models.CharField(max_length=255,blank=True)
    forma_pago=models.CharField(max_length=16,choices=FormaPago.choices)
    total=_dinero()
    estado=models.CharField(max_length=12,choices=Estado.choices,default=Estado.BORRADOR)
    fecha=models.DateField(null=True,blank=True)
    motivo_anulacion=models.CharField(max_length=255,blank=True)
    creado_por=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='+')
    creado_en=models.DateTimeField(auto_now_add=True)
    class Meta:
        indexes=[models.Index(fields=['fecha','estado'],name='comprobante_fecha_estado')]
        constraints=[
            models.CheckConstraint(condition=(
                models.Q(tipo=TipoOperacion.INGRESO,paciente__isnull=False,receptor__isnull=False,beneficiario='') |
                (models.Q(tipo=TipoOperacion.EGRESO,paciente__isnull=True,receptor__isnull=True)&~models.Q(beneficiario=''))
            ),name='comprobante_partes_segun_tipo'),
            models.CheckConstraint(condition=models.Q(total__gt=0),name='comprobante_total_positivo'),
            models.CheckConstraint(condition=models.Q(estado='BORRADOR',fecha__isnull=True)|(~models.Q(estado='BORRADOR')&models.Q(fecha__isnull=False)),name='comprobante_fecha_segun_estado'),
        ]
    @property
    def numero(self):
        prefijo='EGR' if self.tipo==TipoOperacion.EGRESO else 'CMP'
        return f'{prefijo}-{self.pk:06d}'

class DetalleComprobante(models.Model):
    comprobante=models.ForeignKey(Comprobante,on_delete=models.CASCADE,related_name='detalles')
    concepto=models.CharField(max_length=30)
    descripcion=models.CharField(max_length=200)
    cantidad=models.PositiveIntegerField(default=1)
    precio_unitario=_dinero()
    valor=_dinero()
    class Meta:
        ordering=['id']
        constraints=[
            models.CheckConstraint(condition=models.Q(valor__gt=0),name='detalle_valor_positivo'),
            models.CheckConstraint(condition=models.Q(cantidad__gt=0,precio_unitario__gt=0),name='detalle_cantidad_precio_positivos'),
            models.CheckConstraint(condition=models.Q(valor=models.F('cantidad')*models.F('precio_unitario')),name='detalle_valor_segun_cantidad_precio'),
        ]

class Movimiento(models.Model):
    class Tipo(models.TextChoices):
        INGRESO='INGRESO','Ingreso'
        EGRESO='EGRESO','Egreso'
        REVERSO='REVERSO','Reverso'
    comprobante=models.ForeignKey(Comprobante,on_delete=models.PROTECT,related_name='movimientos')
    tipo=models.CharField(max_length=8,choices=Tipo.choices)
    forma_pago=models.CharField(max_length=16,choices=FormaPago.choices)
    valor=_dinero()
    fecha=models.DateField()
    creado_por=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='+')
    creado_en=models.DateTimeField(auto_now_add=True)
    class Meta:
        indexes=[models.Index(fields=['fecha'],name='movimiento_fecha')]
        constraints=[
            # Un solo ingreso y un solo reverso por comprobante, aun con solicitudes simultáneas.
            models.UniqueConstraint(fields=['comprobante','tipo'],name='movimiento_unico_por_tipo'),
            models.CheckConstraint(condition=models.Q(valor__gt=0),name='movimiento_valor_positivo'),
        ]

class Asiento(models.Model):
    movimiento=models.OneToOneField(Movimiento,on_delete=models.PROTECT,related_name='asiento')
    original=models.OneToOneField('self',null=True,blank=True,on_delete=models.PROTECT,related_name='reverso')
    fecha=models.DateField()
    glosa=models.CharField(max_length=300)
    creado_en=models.DateTimeField(auto_now_add=True)
    class Meta:
        indexes=[models.Index(fields=['fecha'],name='asiento_fecha')]

class LineaAsiento(models.Model):
    asiento=models.ForeignKey(Asiento,on_delete=models.PROTECT,related_name='lineas')
    cuenta=models.ForeignKey(CuentaContable,on_delete=models.PROTECT,related_name='lineas')
    debe=_dinero(default=0)
    haber=_dinero(default=0)
    class Meta:
        ordering=['id']
        constraints=[models.CheckConstraint(condition=models.Q(debe__gt=0,haber=0)|models.Q(debe=0,haber__gt=0),name='linea_debe_o_haber')]
