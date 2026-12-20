from django.db.models import Exists, OuterRef

from .models import Cita, Disponibilidad


def disponibilidades():
    return Disponibilidad.objects.select_related('medico').order_by('inicio', 'id')


def disponibilidad_bloqueada(pk):
    return Disponibilidad.objects.select_for_update().get(pk=pk)


def citas_pendientes_solapadas(medico_id, inicio, fin):
    return Cita.objects.filter(medico_id=medico_id, estado=Cita.Estado.PENDIENTE, inicio__lt=fin, fin__gt=inicio).exists()


def paciente_por_id(pk):
    from registros.models import Paciente
    return Paciente.objects.filter(pk=pk).first()


def cubre_atencion(medico_id, inicio, fin):
    return Disponibilidad.objects.filter(medico_id=medico_id, tipo=Disponibilidad.Tipo.ATENCION, inicio__lte=inicio, fin__gte=fin).exists()


def existe_bloqueo(medico_id, inicio, fin):
    return Disponibilidad.objects.filter(medico_id=medico_id, tipo=Disponibilidad.Tipo.BLOQUEO, inicio__lt=fin, fin__gt=inicio).exists()


def crear_cita(**datos):
    return Cita.objects.create(**datos)


def medico_de_cita(pk):
    return Cita.objects.filter(pk=pk).values_list('medico_id', flat=True).first()


def cita_bloqueada(pk):
    return Cita.objects.select_for_update().get(pk=pk)


def citas_por_cedula(cedula):
    return Cita.objects.filter(paciente__tipo_documento='CEDULA', paciente__numero_documento=cedula).order_by('inicio', 'id')


def citas_cubiertas_sin_otra_disponibilidad(medico_id, disponibilidad_id, inicio, fin):
    otras = Disponibilidad.objects.filter(
        medico_id=medico_id, tipo=Disponibilidad.Tipo.ATENCION,
        inicio__lte=OuterRef('inicio'), fin__gte=OuterRef('fin'),
    ).exclude(pk=disponibilidad_id)
    return (Cita.objects.filter(medico_id=medico_id, estado=Cita.Estado.PENDIENTE,
                                inicio__gte=inicio, fin__lte=fin)
            .annotate(otra_cobertura=Exists(otras)).filter(otra_cobertura=False)
            .values_list('inicio', 'fin'))


def cita_tiene_consulta(cita_id):
    return Cita.objects.filter(pk=cita_id, clinical_consultation__isnull=False).exists()
