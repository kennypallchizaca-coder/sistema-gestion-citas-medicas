from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Func, Q, Value


class Intervalo(models.Model):
    inicio = models.DateTimeField()
    fin = models.DateTimeField()

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        if self.inicio and self.fin and self.fin <= self.inicio:
            raise ValidationError({'fin': 'El fin debe ser posterior al inicio.'})


class Disponibilidad(Intervalo):
    class Tipo(models.TextChoices):
        ATENCION = 'ATENCION', 'Atención'
        BLOQUEO = 'BLOQUEO', 'Bloqueo'

    medico = models.ForeignKey('registros.Medico', on_delete=models.PROTECT, related_name='disponibilidades')
    tipo = models.CharField(max_length=8, choices=Tipo.choices)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(fin__gt=F('inicio')), name='disponibilidad_fin_posterior'),
            models.CheckConstraint(condition=Q(tipo__in=['ATENCION', 'BLOQUEO']), name='disponibilidad_tipo_valido'),
        ]


class Cita(Intervalo):
    class Estado(models.TextChoices):
        PENDIENTE = 'PENDIENTE', 'Pendiente'
        ATENDIDA = 'ATENDIDA', 'Atendida'
        CANCELADA = 'CANCELADA', 'Cancelada'

    paciente = models.ForeignKey('registros.Paciente', on_delete=models.PROTECT, related_name='citas')
    medico = models.ForeignKey('registros.Medico', on_delete=models.PROTECT, related_name='citas')
    duracion_minutos = models.PositiveIntegerField()
    motivo = models.TextField()
    estado = models.CharField(max_length=9, choices=Estado.choices, default=Estado.PENDIENTE)
    motivo_cancelacion = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(fin__gt=F('inicio')), name='cita_fin_posterior'),
            models.CheckConstraint(condition=Q(duracion_minutos__gt=0), name='cita_duracion_positiva'),
            models.CheckConstraint(condition=Q(estado__in=['PENDIENTE', 'ATENDIDA', 'CANCELADA']), name='cita_estado_valido'),
            ExclusionConstraint(
                name='cita_medico_sin_solapamiento',
                expressions=[('medico', RangeOperators.EQUAL),
                             (Func(F('inicio'), F('fin'), Value('[)'), function='TSTZRANGE', output_field=DateTimeRangeField()), RangeOperators.OVERLAPS)],
                condition=~Q(estado='CANCELADA'),
            ),
            ExclusionConstraint(
                name='cita_paciente_sin_solapamiento',
                expressions=[('paciente', RangeOperators.EQUAL),
                             (Func(F('inicio'), F('fin'), Value('[)'), function='TSTZRANGE', output_field=DateTimeRangeField()), RangeOperators.OVERLAPS)],
                condition=~Q(estado='CANCELADA'),
            ),
        ]
