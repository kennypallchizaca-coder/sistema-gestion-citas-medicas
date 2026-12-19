from rest_framework import serializers
from .models import Disponibilidad


class EntradaEstricta(serializers.Serializer):
    def to_internal_value(self, data):
        if hasattr(data, 'keys'):
            desconocidos = set(data.keys()) - set(self.fields)
            if desconocidos:
                raise serializers.ValidationError({campo: 'Campo no permitido.' for campo in sorted(desconocidos)})
        return super().to_internal_value(data)


class DisponibilidadInput(EntradaEstricta):
    medico = serializers.IntegerField(min_value=1)
    inicio = serializers.DateTimeField()
    fin = serializers.DateTimeField()
    tipo = serializers.ChoiceField(choices=Disponibilidad.Tipo.choices)


class DisponibilidadUpdate(EntradaEstricta):
    inicio = serializers.DateTimeField(required=False)
    fin = serializers.DateTimeField(required=False)
    tipo = serializers.ChoiceField(choices=Disponibilidad.Tipo.choices, required=False)


class DisponibilidadOutput(serializers.ModelSerializer):
    class Meta:
        model = Disponibilidad
        fields = ('id', 'medico', 'inicio', 'fin', 'tipo')


class ReservaInput(EntradaEstricta):
    paciente = serializers.IntegerField(min_value=1)
    medico = serializers.IntegerField(min_value=1)
    inicio = serializers.DateTimeField()
    motivo = serializers.CharField(allow_blank=False, trim_whitespace=True)


class CitaOutput(serializers.ModelSerializer):
    class Meta:
        from .models import Cita
        model = Cita
        fields = ('id', 'paciente', 'medico', 'inicio', 'fin', 'duracion_minutos', 'motivo', 'estado')


class ReprogramacionInput(EntradaEstricta):
    medico = serializers.IntegerField(min_value=1)
    inicio = serializers.DateTimeField()
    motivo = serializers.CharField(allow_blank=False, trim_whitespace=True)


class CancelacionInput(EntradaEstricta):
    motivo = serializers.CharField(allow_blank=False, trim_whitespace=True)


class CitaConsultaOutput(serializers.ModelSerializer):
    class Meta:
        from .models import Cita
        model = Cita
        fields = ('id', 'inicio', 'fin', 'medico', 'estado')
