from zoneinfo import ZoneInfo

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


def _validar_cobertura_citas(obj, inicio=None, fin=None, tipo=None):
    if obj.tipo != Disponibilidad.Tipo.ATENCION:
        return
    citas = repo.citas_cubiertas_sin_otra_disponibilidad(
        obj.medico_id, obj.pk, obj.inicio, obj.fin
    )
    for inicio_cita, fin_cita in citas:
        if (tipo != Disponibilidad.Tipo.ATENCION or inicio > inicio_cita or fin < fin_cita):
            raise ValidationError({'detail': 'La operación dejaría citas pendientes sin cobertura de atención.'})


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
    _validar_cobertura_citas(obj, inicio, fin, tipo)
    obj.inicio, obj.fin, obj.tipo = inicio, fin, tipo
    if _datos(obj) != anterior:
        obj.save(update_fields=['inicio', 'fin', 'tipo'])
        core_repo.audit(actor, 'DISPONIBILIDAD_ACTUALIZADA', 'disponibilidad', obj.pk, {'anterior': anterior, 'nuevo': _datos(obj)})
    return obj


@transaction.atomic
def eliminar_disponibilidad(actor, pk):
    obj = _obtener(pk)
    _validar_cobertura_citas(obj)
    anterior = _datos(obj)
    obj.delete()
    core_repo.audit(actor, 'DISPONIBILIDAD_ELIMINADA', 'disponibilidad', pk, {'anterior': anterior})


def _validar_horario_general(parametro, inicio, fin):
    if parametro.opening_time is None:
        return
    zona=ZoneInfo(parametro.timezone_name)
    inicio=inicio.astimezone(zona)
    fin=fin.astimezone(zona)
    if (inicio.date() != fin.date() or inicio.time() < parametro.opening_time
            or fin.time() > parametro.closing_time):
        raise ValidationError({'inicio': 'La cita debe estar dentro del horario general del consultorio.'})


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
            parametro = core_repo.lock_parameter()
            duracion = parametro.duration_minutes
            inicio = data['inicio']
            try:
                fin = inicio + timedelta(minutes=duracion)
            except OverflowError:
                raise ValidationError({'inicio': 'La fecha excede el rango permitido.'})
            _validar_horario_general(parametro, inicio, fin)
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


class _MedicoCambiado(Exception):
    pass


def _bloquear_cita_y_medicos(pk, destino=None):
    medico_actual = repo.medico_de_cita(pk)
    if medico_actual is None:
        raise NotFound('Cita inexistente.')
    medicos = {}
    for medico_id in sorted({medico_actual, destino} - {None}):
        medicos[medico_id] = _medico_bloqueado(medico_id)
    try:
        cita = repo.cita_bloqueada(pk)
    except repo.Cita.DoesNotExist:
        raise NotFound('Cita inexistente.')
    if cita.medico_id != medico_actual:
        raise _MedicoCambiado()
    if cita.estado != repo.Cita.Estado.PENDIENTE:
        raise ValidationError({'detail': 'Solo se pueden modificar citas pendientes.'})
    return cita, medicos


def reprogramar_cita(actor, pk, data):
    from datetime import timedelta
    from django.db import IntegrityError

    while True:
        try:
            with transaction.atomic():
                cita, medicos = _bloquear_cita_y_medicos(pk, data['medico'])
                medico = medicos[data['medico']]
                if medico.pk != cita.medico_id and repo.cita_tiene_consulta(cita.pk):
                    raise ValidationError({'medico': 'No se puede cambiar el médico de una cita con consulta iniciada.'})
                if not medico.activo:
                    raise ValidationError({'medico': 'El médico está inactivo.'})
                inicio = data['inicio']
                try:
                    fin = inicio + timedelta(minutes=cita.duracion_minutos)
                except OverflowError:
                    raise ValidationError({'inicio': 'La fecha excede el rango permitido.'})
                _validar_horario_general(core_repo.lock_parameter(), inicio, fin)
                if not repo.cubre_atencion(medico.pk, inicio, fin):
                    raise ValidationError({'inicio': 'La cita debe estar contenida en un intervalo de atención.'})
                if repo.existe_bloqueo(medico.pk, inicio, fin):
                    raise ValidationError({'inicio': 'El horario tiene un bloqueo.'})
                anterior = {'medico': cita.medico_id, 'inicio': cita.inicio.isoformat(), 'fin': cita.fin.isoformat()}
                cita.medico, cita.inicio, cita.fin = medico, inicio, fin
                cita.save(update_fields=['medico', 'inicio', 'fin'])
                nuevo = {'medico': medico.pk, 'inicio': inicio.isoformat(), 'fin': fin.isoformat()}
                core_repo.audit(actor, 'CITA_REPROGRAMADA', 'cita', cita.pk,
                                {'anterior': anterior, 'nuevo': nuevo, 'motivo': data['motivo']})
                return cita
        except _MedicoCambiado:
            continue
        except IntegrityError as exc:
            nombre = getattr(getattr(exc.__cause__, 'diag', None), 'constraint_name', None)
            if nombre in ('cita_medico_sin_solapamiento', 'cita_paciente_sin_solapamiento'):
                raise ConflictoCita() from exc
            raise


def cancelar_cita(actor, pk, motivo):
    while True:
        try:
            with transaction.atomic():
                cita, _ = _bloquear_cita_y_medicos(pk)
                cita.estado = repo.Cita.Estado.CANCELADA
                cita.motivo_cancelacion = motivo
                cita.save(update_fields=['estado', 'motivo_cancelacion'])
                core_repo.audit(actor, 'CITA_CANCELADA', 'cita', cita.pk,
                                {'motivo': motivo, 'estado_anterior': repo.Cita.Estado.PENDIENTE,
                                 'estado_nuevo': repo.Cita.Estado.CANCELADA})
                return cita
        except _MedicoCambiado:
            continue


def consultar_por_cedula(cedula):
    from registros.validadores import cedula_valida
    if not cedula_valida(cedula):
        raise ValidationError({'cedula': 'Cédula ecuatoriana inválida.'})
    return repo.citas_por_cedula(cedula)
