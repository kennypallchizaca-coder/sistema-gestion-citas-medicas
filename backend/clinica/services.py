from django.core.exceptions import ObjectDoesNotExist
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError
from core import repositories as core_repo
from . import integrations, repositories as repo
from .models import Certificate, Consultation, MedicalOrder, Prescription


class Conflict(APIException):
    status_code = 409
    default_detail = 'Conflicto con el estado actual del recurso.'
    default_code = 'conflict'


def _role(actor):
    return getattr(getattr(actor, 'profile', None), 'role', None)


def _require_doctor(actor):
    if not (actor and actor.is_authenticated and actor.is_active and _role(actor) == 'DOCTOR'):
        raise PermissionDenied('Solo un médico puede operar sobre consultas.')


def _locked(pk):
    try:
        return repo.lock_consultation(pk)
    except Consultation.DoesNotExist:
        raise NotFound('Consulta inexistente.')


def _ensure_treating_doctor(consultation, actor):
    if consultation.doctor_id != actor.pk:
        raise PermissionDenied('Solo el médico tratante puede operar sobre esta consulta.')


@transaction.atomic
def create_consultation(actor, appointment_id, reason='', diagnosis='', notes='',
                        antecedents=None, findings=None, plan=None):
    _require_doctor(actor)
    try:
        appointment = integrations.get_appointment(appointment_id)
    except ObjectDoesNotExist:
        raise ValidationError({'appointment_id': ['La cita no existe.']})
    except integrations.IntegrationError as exc:
        raise ValidationError({'appointment_id': [str(exc)]})
    if appointment.doctor_id != actor.pk:
        raise PermissionDenied('Solo el médico tratante de la cita puede crear la consulta.')
    if appointment.status != 'PENDIENTE':
        raise Conflict('Solo se puede abrir una consulta para una cita pendiente.')
    try:
        repo.consultation_by_appointment(appointment_id)
    except Consultation.DoesNotExist:
        pass
    else:
        raise ValidationError({'appointment_id': ['Ya existe una consulta para esta cita.']})
    try:
        with transaction.atomic():
            return repo.create_consultation(
                appointment_id=appointment_id,
                patient_id=appointment.patient_id,
                doctor_id=actor.pk,
                appointment_record_id=appointment_id,
                patient_record_id=appointment.patient_id,
                clinician_record_id=appointment.clinician_id,
                reason=reason,
                diagnosis=diagnosis,
                notes=notes,
                antecedents=antecedents,
                findings=findings,
                plan=plan,
            )
    except IntegrityError:
        raise ValidationError({'appointment_id': ['Ya existe una consulta para esta cita.']})


def get_consultation(actor, pk):
    role = _role(actor)
    if role not in ('DOCTOR', 'ADMIN'):
        raise PermissionDenied('No tiene permiso para ver consultas.')
    try:
        consultation = repo.consultation_by_id(pk)
    except Consultation.DoesNotExist:
        raise NotFound('Consulta inexistente.')
    if role == 'DOCTOR':
        _ensure_treating_doctor(consultation, actor)
    return consultation


@transaction.atomic
def update_consultation(actor, pk, data):
    _require_doctor(actor)
    consultation = _locked(pk)
    _ensure_treating_doctor(consultation, actor)
    if consultation.status == Consultation.Status.CLOSED:
        raise Conflict('La consulta está cerrada y no puede editarse.')
    fields = {key: value for key, value in data.items() if key in ('reason', 'diagnosis', 'notes', 'antecedents', 'findings', 'plan')}
    for key, value in fields.items():
        setattr(consultation, key, value)
    if fields:
        consultation.save()
    return consultation


@transaction.atomic
def close_consultation(actor, pk, reason, diagnosis, antecedents, findings, plan):
    _require_doctor(actor)
    values = {
        key: (value or '').strip() for key, value in (
            ('reason', reason), ('diagnosis', diagnosis), ('antecedents', antecedents),
            ('findings', findings), ('plan', plan),
        )
    }
    errors = {key: ['Este campo no puede estar vacío.'] for key, value in values.items() if not value}
    if errors:
        raise ValidationError(errors)
    consultation = _locked(pk)
    _ensure_treating_doctor(consultation, actor)
    if consultation.status == Consultation.Status.CLOSED:
        raise Conflict('La consulta ya está cerrada.')
    if not consultation.appointment_record_id:
        raise Conflict('No se puede cerrar una consulta sin vínculo verificado con la cita.')
    for key, value in values.items():
        setattr(consultation, key, value)
    consultation.status = Consultation.Status.CLOSED
    consultation.closed_at = timezone.now()
    consultation.save()
    core_repo.audit(
        actor,
        'CONSULTATION_CLOSED',
        'consultation',
        consultation.pk,
        {'appointment_id': consultation.appointment_record_id, 'status': consultation.status},
    )
    try:
        integrations.mark_appointment_attended(
            consultation.appointment_record_id, doctor_id=actor.pk,
            patient_id=consultation.patient_record_id, clinician_id=consultation.clinician_record_id,
        )
    except ObjectDoesNotExist as exc:
        raise Conflict('La cita vinculada ya no existe.') from exc
    except integrations.IntegrationError as exc:
        raise Conflict(str(exc)) from exc
    return consultation


@transaction.atomic
def create_amendment(actor, consultation_pk, reason, text):
    _require_doctor(actor)
    reason = (reason or '').strip()
    text = (text or '').strip()
    errors = {}
    if not reason:
        errors['reason'] = ['Este campo no puede estar vacío.']
    if not text:
        errors['text'] = ['Este campo no puede estar vacío.']
    if errors:
        raise ValidationError(errors)
    consultation = _locked(consultation_pk)
    _ensure_treating_doctor(consultation, actor)
    if consultation.status != Consultation.Status.CLOSED:
        raise Conflict('Solo se puede enmendar una consulta cerrada.')
    amendment = repo.create_amendment(
        consultation=consultation,
        author=actor,
        reason=reason,
        text=text,
    )
    core_repo.audit(
        actor,
        'CONSULTATION_AMENDED',
        'consultation_amendment',
        amendment.pk,
        {'consultation_id': consultation.pk, 'patient_id': consultation.patient_id},
    )
    return amendment


def get_patient_history(actor, patient_id):
    if not (actor and actor.is_authenticated and actor.is_active):
        raise PermissionDenied('No tiene permiso para ver la historia clínica.')
    role = _role(actor)
    if role not in ('ADMIN', 'DOCTOR'):
        raise PermissionDenied('No tiene permiso para ver la historia clínica.')
    if role == 'DOCTOR' and not repo.doctor_has_patient(actor.pk, patient_id):
        raise PermissionDenied('No tiene relación clínica con el paciente.')
    history = repo.patient_history(patient_id)
    if role == 'DOCTOR':
        history = repo.visible_patient_history(history, actor.pk)
    core_repo.audit(actor, 'CLINICAL_HISTORY_ACCESSED', 'patient', patient_id)
    return history


def get_patient_timeline(actor, patient_id):
    timeline = []
    for consultation in get_patient_history(actor, patient_id).filter(
        status=Consultation.Status.CLOSED,
    ).prefetch_related('prescriptions__items', 'medical_orders', 'certificates'):
        def event(kind, record, timestamp):
            return {
                'type': kind.upper(), 'consultation_id': consultation.pk,
                'timestamp': timestamp, kind: record,
            }

        timeline.append(event('consultation', consultation, consultation.closed_at))
        for kind, records, field in (
            ('amendment', consultation.amendments.all(), 'created_at'),
            ('prescription', consultation.prescriptions.all(), 'created_at'),
            ('medical_order', consultation.medical_orders.all(), 'created_at'),
            ('certificate', consultation.certificates.all(), 'issued_at'),
        ):
            timeline.extend(event(kind, record, getattr(record, field)) for record in records)
    return sorted(timeline, key=lambda item: (
        item['timestamp'], item['consultation_id'], item['type'],
        item[item['type'].lower()].pk,
    ))


def _prescription_fields(item):
    """Valida y normaliza los campos de un ítem de prescripción.

    >>> _prescription_fields({'medication': 'Paracetamol', 'dose': '500 mg',
    ...                       'frequency': 'Cada 8 horas', 'duration': '3 días',
    ...                       'administration_route': 'Oral', 'quantity': '2'})
    {'medication': 'Paracetamol', 'dose': '500 mg', 'frequency': 'Cada 8 horas', 'duration': '3 días', 'administration_route': 'Oral', 'quantity': 2}
    >>> _prescription_fields({})['medication']
    ['Este campo no puede estar vacío.']
    >>> _prescription_fields({'quantity': 0})['quantity']
    ['Debe ser un entero mayor o igual a 1.']
    """
    fields = {}
    for field in ('medication', 'dose', 'frequency', 'duration', 'administration_route'):
        value = item.get(field)
        value = value.strip() if isinstance(value, str) else ''
        if not value:
            fields[field] = ['Este campo no puede estar vacío.']
        else:
            fields[field] = value
    try:
        quantity = int(item.get('quantity'))
    except (TypeError, ValueError):
        quantity = 0
    if quantity < 1:
        fields['quantity'] = ['Debe ser un entero mayor o igual a 1.']
    else:
        fields['quantity'] = quantity
    return fields


@transaction.atomic
def create_prescription(actor, consultation_pk, items):
    _require_doctor(actor)
    if not items:
        raise ValidationError({'items': ['Debe incluir al menos un ítem.']})
    cleaned = []
    errors = {}
    for index, item in enumerate(items):
        fields = _prescription_fields(item)
        item_errors = {key: value for key, value in fields.items() if isinstance(value, list)}
        if item_errors:
            errors[index] = item_errors
        else:
            cleaned.append(fields)
    if errors:
        raise ValidationError({'items': errors})
    consultation = _locked(consultation_pk)
    _ensure_treating_doctor(consultation, actor)
    if consultation.status != Consultation.Status.CLOSED:
        raise Conflict('Solo se puede prescribir desde una consulta cerrada.')
    prescription = repo.create_prescription(consultation=consultation)
    for item in cleaned:
        repo.create_prescription_item(prescription=prescription, **item)
    core_repo.audit(
        actor,
        'PRESCRIPTION_CREATED',
        'prescription',
        prescription.pk,
        {
            'consultation_id': consultation.pk,
            'patient_id': consultation.patient_id,
            'item_count': len(cleaned),
        },
    )
    return repo.prescription_by_id(prescription.pk)


def get_prescription(actor, pk):
    role = _role(actor)
    if role not in ('DOCTOR', 'ADMIN'):
        raise PermissionDenied('No tiene permiso para ver prescripciones.')
    try:
        prescription = repo.prescription_by_id(pk)
    except Prescription.DoesNotExist:
        raise NotFound('Prescripción inexistente.')
    if role == 'DOCTOR' and prescription.consultation.doctor_id != actor.pk:
        raise PermissionDenied('Solo el médico tratante puede ver esta prescripción.')
    return prescription


def list_prescriptions(actor, consultation_id=None):
    role = _role(actor)
    if role not in ('DOCTOR', 'ADMIN'):
        raise PermissionDenied('No tiene permiso para ver prescripciones.')
    if consultation_id is not None:
        try:
            consultation = repo.consultation_by_id(consultation_id)
        except Consultation.DoesNotExist:
            raise NotFound('Consulta inexistente.')
        if role == 'DOCTOR':
            _ensure_treating_doctor(consultation, actor)
        return repo.prescriptions(consultation.pk)
    if role == 'ADMIN':
        return repo.all_prescriptions()
    return repo.doctor_prescriptions(actor.pk)


@transaction.atomic
def create_medical_order(actor, consultation_pk, order_type='', description='', studies='', indications=''):
    _require_doctor(actor)
    order_type = (order_type or '').strip()
    description = (description or '').strip()
    studies = (studies or '').strip()
    indications = (indications or '').strip()
    errors = {}
    if not order_type:
        errors['order_type'] = ['Este campo no puede estar vacío.']
    if not description and not studies:
        errors['description'] = ['Debe indicar una descripción o estudios.']
        errors['studies'] = ['Debe indicar una descripción o estudios.']
    if errors:
        raise ValidationError(errors)
    consultation = _locked(consultation_pk)
    _ensure_treating_doctor(consultation, actor)
    if consultation.status != Consultation.Status.CLOSED:
        raise Conflict('Solo se puede emitir una orden desde una consulta cerrada.')
    order = repo.create_medical_order(
        consultation=consultation,
        order_type=order_type,
        description=description,
        studies=studies,
        indications=indications,
    )
    core_repo.audit(
        actor,
        'MEDICAL_ORDER_CREATED',
        'medical_order',
        order.pk,
        {
            'consultation_id': consultation.pk,
            'patient_id': consultation.patient_id,
            'order_type': order.order_type,
        },
    )
    return repo.medical_order_by_id(order.pk)


def get_medical_order(actor, pk):
    role = _role(actor)
    if role not in ('DOCTOR', 'ADMIN'):
        raise PermissionDenied('No tiene permiso para ver órdenes médicas.')
    try:
        order = repo.medical_order_by_id(pk)
    except MedicalOrder.DoesNotExist:
        raise NotFound('Orden médica inexistente.')
    if role == 'DOCTOR' and order.consultation.doctor_id != actor.pk:
        raise PermissionDenied('Solo el médico tratante puede ver esta orden médica.')
    return order


def list_medical_orders(actor, consultation_id=None):
    role = _role(actor)
    if role not in ('DOCTOR', 'ADMIN'):
        raise PermissionDenied('No tiene permiso para ver órdenes médicas.')
    if consultation_id is not None:
        try:
            consultation = repo.consultation_by_id(consultation_id)
        except Consultation.DoesNotExist:
            raise NotFound('Consulta inexistente.')
        if role == 'DOCTOR':
            _ensure_treating_doctor(consultation, actor)
        return repo.medical_orders(consultation.pk)
    if role == 'ADMIN':
        return repo.all_medical_orders()
    return repo.doctor_medical_orders(actor.pk)


@transaction.atomic
def create_certificate(actor, consultation_pk, description, rest_start_date, rest_end_date):
    _require_doctor(actor)
    description = (description or '').strip()
    errors = {}
    if not description:
        errors['description'] = ['Este campo no puede estar vacío.']
    if rest_end_date is not None and rest_start_date is not None and rest_end_date <= rest_start_date:
        errors['rest_end_date'] = ['La fecha de fin debe ser posterior a la fecha de inicio (al menos un día).']
    if errors:
        raise ValidationError(errors)
    consultation = _locked(consultation_pk)
    _ensure_treating_doctor(consultation, actor)
    if consultation.status != Consultation.Status.CLOSED:
        raise Conflict('Solo se puede emitir un certificado desde una consulta cerrada.')
    certificate = repo.create_certificate(
        consultation=consultation,
        description=description,
        rest_start_date=rest_start_date,
        rest_end_date=rest_end_date,
        issued_by=actor,
    )
    core_repo.audit(
        actor,
        'CERTIFICATE_ISSUED',
        'certificate',
        certificate.pk,
        {
            'consultation_id': consultation.pk,
            'patient_id': consultation.patient_id,
            'code': certificate.code,
        },
    )
    return repo.certificate_by_id(certificate.pk)


def get_certificate(actor, pk):
    role = _role(actor)
    if role not in ('DOCTOR', 'ADMIN'):
        raise PermissionDenied('No tiene permiso para ver certificados.')
    try:
        certificate = repo.certificate_by_id(pk)
    except Certificate.DoesNotExist:
        raise NotFound('Certificado inexistente.')
    if role == 'DOCTOR' and certificate.consultation.doctor_id != actor.pk:
        raise PermissionDenied('Solo el médico tratante puede ver este certificado.')
    return certificate


def list_certificates(actor, consultation_id=None):
    role = _role(actor)
    if role not in ('DOCTOR', 'ADMIN'):
        raise PermissionDenied('No tiene permiso para ver certificados.')
    if consultation_id is not None:
        try:
            consultation = repo.consultation_by_id(consultation_id)
        except Consultation.DoesNotExist:
            raise NotFound('Consulta inexistente.')
        if role == 'DOCTOR':
            _ensure_treating_doctor(consultation, actor)
        return repo.certificates(consultation.pk)
    if role == 'ADMIN':
        return repo.all_certificates()
    return repo.doctor_certificates(actor.pk)


@transaction.atomic
def annul_certificate(actor, pk, reason):
    _require_doctor(actor)
    reason = (reason or '').strip()
    if not reason:
        raise ValidationError({'reason': ['Este campo no puede estar vacío.']})
    try:
        certificate = repo.lock_certificate(pk)
    except Certificate.DoesNotExist:
        raise NotFound('Certificado inexistente.')
    if certificate.issued_by_id != actor.pk:
        raise PermissionDenied('Solo el médico emisor puede anular este certificado.')
    if certificate.status == Certificate.Status.VOIDED:
        raise Conflict('El certificado ya está anulado.')
    certificate.status = Certificate.Status.VOIDED
    certificate.annulled_by = actor
    certificate.annulled_at = timezone.now()
    certificate.annulment_reason = reason
    certificate.save(update_fields=['status', 'annulled_by', 'annulled_at', 'annulment_reason'])
    core_repo.audit(
        actor,
        'CERTIFICATE_VOIDED',
        'certificate',
        certificate.pk,
        {
            'consultation_id': certificate.consultation_id,
            'patient_id': certificate.consultation.patient_id,
            'code': certificate.code,
        },
    )
    return certificate
