from django.contrib.auth import get_user_model
from rest_framework import serializers
from .models import Paciente
from .validadores import cedula_valida

# Entrada: solo los campos permitidos (nunca id, activo ni paciente).
def _usuario(): return serializers.PrimaryKeyRelatedField(source='usuario',queryset=get_user_model().objects.all(),required=False,allow_null=True)

class PacienteInput(serializers.Serializer):
    usuario_id=_usuario()
    tipo_documento=serializers.ChoiceField(choices=Paciente.TipoDocumento.choices)
    numero_documento=serializers.CharField(max_length=20)
    nombres=serializers.CharField(max_length=150)
    fecha_nacimiento=serializers.DateField()
    contacto=serializers.CharField(max_length=150,required=False,allow_blank=True)
    def validate(self,data):
        tipo=data.get('tipo_documento'); numero=data.get('numero_documento')
        if (tipo is None)!=(numero is None):
            falta='tipo_documento' if tipo is None else 'numero_documento'
            raise serializers.ValidationError({falta:'Envíe tipo_documento y numero_documento juntos.'})
        if tipo==Paciente.TipoDocumento.CEDULA and not cedula_valida(numero):
            raise serializers.ValidationError({'numero_documento':'Cédula inválida.'})
        return data

class ReceptorInput(serializers.Serializer):
    razon_social=serializers.CharField(max_length=200)
    identificacion=serializers.CharField(max_length=20)
    direccion=serializers.CharField(max_length=255,required=False,allow_blank=True)
    contacto=serializers.CharField(max_length=150,required=False,allow_blank=True)

class ColaboradorInput(serializers.Serializer):
    usuario_id=_usuario()
    documento=serializers.CharField(max_length=20)
    nombres=serializers.CharField(max_length=150)
    rol=serializers.CharField(max_length=60)

class MedicoInput(ColaboradorInput):
    rol=serializers.CharField(max_length=60,default='Médico')
    especialidad=serializers.CharField(max_length=100)
    identificador_profesional=serializers.CharField(max_length=50)

# Salida
class PacienteOutput(serializers.Serializer):
    id=serializers.IntegerField()
    usuario_id=serializers.IntegerField(allow_null=True)
    tipo_documento=serializers.CharField()
    numero_documento=serializers.CharField()
    nombres=serializers.CharField()
    fecha_nacimiento=serializers.DateField()
    contacto=serializers.CharField()

class ReceptorOutput(serializers.Serializer):
    id=serializers.IntegerField()
    paciente_id=serializers.IntegerField()
    razon_social=serializers.CharField()
    identificacion=serializers.CharField()
    direccion=serializers.CharField()
    contacto=serializers.CharField()

class ColaboradorOutput(serializers.Serializer):
    id=serializers.IntegerField()
    usuario_id=serializers.IntegerField(allow_null=True)
    documento=serializers.CharField()
    nombres=serializers.CharField()
    rol=serializers.CharField()
    activo=serializers.BooleanField()

class MedicoOutput(ColaboradorOutput):
    especialidad=serializers.CharField()
    identificador_profesional=serializers.CharField()
