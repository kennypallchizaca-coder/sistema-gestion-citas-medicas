from django.db import transaction
from rest_framework.exceptions import NotFound, ValidationError
from core import repositories as core_repo
from registros import repositories as registros_repo
from . import repositories as repo
from .models import Disponibilidad


def listar_disponibilidades():
    return repo.disponibilidades()


def _medico_bloqueado(pk):
    try:
        return registros_repo.locked_medico(pk)
    except registros_repo.Medico.DoesNotExist:
        raise ValidationError({'medico': 'Médico inexistente.'})


def _validar(inicio, fin, tipo, medico):
    if fin <= inicio:
        raise ValidationError({'fin': 'El fin debe ser posterior al inicio.'})
    if tipo == Disponibilidad.Tipo.BLOQUEO and repo.citas_pendientes_solapadas(medico.pk, inicio, fin):
        raise ValidationError({'detail': 'El bloqueo afecta citas pendientes que deben resolverse primero.'})


def _datos(obj):
    return {'medico': obj.medico_id, 'inicio': obj.inicio.isoformat(), 'fin': obj.fin.isoformat(), 'tipo': obj.tipo}


@transaction.atomic
def crear_disponibilidad(actor, data):
    medico = _medico_bloqueado(data['medico'])
    _validar(data['inicio'], data['fin'], data['tipo'], medico)
    obj = Disponibilidad.objects.create(medico=medico, inicio=data['inicio'], fin=data['fin'], tipo=data['tipo'])
    core_repo.audit(actor, 'DISPONIBILIDAD_CREADA', 'disponibilidad', obj.pk, {'nuevo': _datos(obj)})
    return obj


def _obtener(pk):
    try:
        # Read the owner first, then acquire locks in the same order as creation.
        medico_id = Disponibilidad.objects.values_list('medico_id', flat=True).get(pk=pk)
        _medico_bloqueado(medico_id)
        return repo.disponibilidad_bloqueada(pk)
    except Disponibilidad.DoesNotExist:
        raise NotFound('Disponibilidad inexistente.')


@transaction.atomic
def actualizar_disponibilidad(actor, pk, data):
    obj = _obtener(pk)
    anterior = _datos(obj)
    inicio = data.get('inicio', obj.inicio)
    fin = data.get('fin', obj.fin)
    tipo = data.get('tipo', obj.tipo)
    _validar(inicio, fin, tipo, obj.medico)
    obj.inicio, obj.fin, obj.tipo = inicio, fin, tipo
    if _datos(obj) != anterior:
        obj.save(update_fields=['inicio', 'fin', 'tipo'])
        core_repo.audit(actor, 'DISPONIBILIDAD_ACTUALIZADA', 'disponibilidad', obj.pk, {'anterior': anterior, 'nuevo': _datos(obj)})
    return obj


@transaction.atomic
def eliminar_disponibilidad(actor, pk):
    obj = _obtener(pk)
    anterior = _datos(obj)
    obj.delete()
    core_repo.audit(actor, 'DISPONIBILIDAD_ELIMINADA', 'disponibilidad', pk, {'anterior': anterior})


class ConflictoCita(Exception):
    pass


def reservar_cita(actor, data):
    from datetime import timedelta
    from django.db import IntegrityError
    from registros.services import medico_activo

    try:
        with transaction.atomic():
            # The same doctor lock is used by availability mutations and deactivation.
            medico = medico_activo(data['medico'])
            paciente = repo.paciente_por_id(data['paciente'])
            if paciente is None:
                raise ValidationError({'paciente': 'Paciente inexistente.'})
            duracion = core_repo.lock_parameter().duration_minutes
            inicio = data['inicio']
            try:
                fin = inicio + timedelta(minutes=duracion)
            except OverflowError:
                raise ValidationError({'inicio': 'La fecha excede el rango permitido.'})
            if not repo.cubre_atencion(medico.pk, inicio, fin):
                raise ValidationError({'inicio': 'La cita debe estar contenida en un intervalo de atención.'})
            if repo.existe_bloqueo(medico.pk, inicio, fin):
                raise ValidationError({'inicio': 'El horario tiene un bloqueo.'})
            cita = repo.crear_cita(paciente=paciente, medico=medico, inicio=inicio, fin=fin,
                                   duracion_minutos=duracion, motivo=data['motivo'])
            core_repo.audit(actor, 'CITA_CREADA', 'cita', cita.pk,
                            {'paciente': paciente.pk, 'medico': medico.pk,
                             'inicio': inicio.isoformat(), 'fin': fin.isoformat(),
                             'duracion_minutos': duracion})
            return cita
    except IntegrityError as exc:
        nombre = getattr(getattr(exc.__cause__, 'diag', None), 'constraint_name', None)
        if nombre in ('cita_medico_sin_solapamiento', 'cita_paciente_sin_solapamiento'):
            raise ConflictoCita() from exc
        raise
