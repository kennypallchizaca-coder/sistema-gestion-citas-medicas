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
