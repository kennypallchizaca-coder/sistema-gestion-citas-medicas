from .models import Cita, Disponibilidad


def disponibilidades():
    return Disponibilidad.objects.select_related('medico').order_by('inicio', 'id')


def disponibilidad_bloqueada(pk):
    return Disponibilidad.objects.select_for_update().get(pk=pk)


def citas_pendientes_solapadas(medico_id, inicio, fin):
    return Cita.objects.filter(medico_id=medico_id, estado=Cita.Estado.PENDIENTE, inicio__lt=fin, fin__gt=inicio).exists()
