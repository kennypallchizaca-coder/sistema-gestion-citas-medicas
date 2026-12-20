from django.core.management.base import BaseCommand
from django.db import transaction
from caja.models import CuentaContable, ReglaContable, FormaPago

CUENTAS=[('1.1.01','Caja general','ACTIVO'),('1.1.02','Bancos','ACTIVO'),('1.1.03','Tarjetas por cobrar','ACTIVO'),
    ('4.1.01','Ingresos por consultas','INGRESO'),('4.1.02','Ingresos por procedimientos','INGRESO')]
COBRO={'EFECTIVO':'1.1.01','TRANSFERENCIA':'1.1.02','TARJETA':'1.1.03'}
CONCEPTOS={'CONSULTA':('Consulta médica','4.1.01'),'PROCEDIMIENTO':('Procedimiento','4.1.02')}

class Command(BaseCommand):
    help='Carga un plan de cuentas y reglas contables ficticios para la demostración.'

    def add_arguments(self,parser):
        parser.add_argument('--con-egresos',action='store_true',help='Incluye ejemplos de gastos operativos.')
    @transaction.atomic
    def handle(self,*args,**kwargs):
        cuentas={codigo:CuentaContable.objects.get_or_create(codigo=codigo,defaults={'nombre':nombre,'tipo':tipo})[0] for codigo,nombre,tipo in CUENTAS}
        for concepto,(descripcion,ingreso) in CONCEPTOS.items():
            for forma in FormaPago.values:
                ReglaContable.objects.get_or_create(tipo='INGRESO',concepto=concepto,forma_pago=forma,defaults={
                    'descripcion':descripcion,'cuenta_debe':cuentas[COBRO[forma]],'cuenta_haber':cuentas[ingreso]})
        if kwargs['con_egresos']:
            gasto=CuentaContable.objects.get_or_create(codigo='5.1.01',defaults={
                'nombre':'Gastos operativos','tipo':'GASTO'})[0]
            for forma in (FormaPago.EFECTIVO,FormaPago.TRANSFERENCIA):
                ReglaContable.objects.get_or_create(tipo='EGRESO',concepto='MATERIALES',forma_pago=forma,defaults={
                    'descripcion':'Compra de materiales','cuenta_debe':gasto,'cuenta_haber':cuentas[COBRO[forma]]})
        self.stdout.write('Cuentas y reglas ficticias disponibles.')
