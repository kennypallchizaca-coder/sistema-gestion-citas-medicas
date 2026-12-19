from django.db import models
from django.conf import settings

def no_vacio(modelo,campo): return models.CheckConstraint(condition=~models.Q(**{campo:''}),name=f'{modelo}_{campo}_no_vacio')

class Paciente(models.Model):
    class TipoDocumento(models.TextChoices):
        CEDULA='CEDULA','Cédula'
        PASAPORTE='PASAPORTE','Pasaporte'
    usuario=models.OneToOneField(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL,related_name='paciente')
    tipo_documento=models.CharField(max_length=16,choices=TipoDocumento.choices)
    numero_documento=models.CharField(max_length=20)
    nombres=models.CharField(max_length=150)
    fecha_nacimiento=models.DateField()
    contacto=models.CharField(max_length=150)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['tipo_documento','numero_documento'],name='paciente_documento_unico'),
            no_vacio('paciente','numero_documento'),no_vacio('paciente','nombres')]

class Receptor(models.Model):
    paciente=models.ForeignKey(Paciente,on_delete=models.PROTECT,related_name='receptores')
    razon_social=models.CharField(max_length=200)
    identificacion=models.CharField(max_length=20)
    direccion=models.CharField(max_length=255)
    contacto=models.CharField(max_length=150)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['paciente','identificacion'],name='receptor_paciente_identificacion_unico'),
            no_vacio('receptor','razon_social'),no_vacio('receptor','identificacion')]

class Colaborador(models.Model):
    usuario=models.OneToOneField(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL,related_name='colaborador')
    documento=models.CharField(max_length=20,unique=True)
    nombres=models.CharField(max_length=150)
    rol=models.CharField(max_length=60)
    activo=models.BooleanField(default=True)
    class Meta:
        constraints=[no_vacio('colaborador','documento'),no_vacio('colaborador','nombres'),no_vacio('colaborador','rol')]

class Medico(Colaborador):
    especialidad=models.CharField(max_length=100)
    identificador_profesional=models.CharField(max_length=50,unique=True)
    class Meta:
        constraints=[no_vacio('medico','especialidad'),no_vacio('medico','identificador_profesional')]
