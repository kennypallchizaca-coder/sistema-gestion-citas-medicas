import uuid
from django.conf import settings
from django.db import models


def generate_certificate_code():
    return uuid.uuid4().hex


class Consultation(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'BORRADOR', 'Borrador'
        CLOSED = 'CERRADA', 'Cerrada'

    appointment_id = models.PositiveBigIntegerField(db_index=True)
    patient_id = models.PositiveBigIntegerField()
    doctor_id = models.PositiveBigIntegerField()
    appointment_record = models.OneToOneField(
        'agenda.Cita', on_delete=models.PROTECT, null=True, related_name='clinical_consultation',
    )
    patient_record = models.ForeignKey(
        'registros.Paciente', on_delete=models.PROTECT, null=True, related_name='clinical_consultations',
    )
    clinician_record = models.ForeignKey(
        'registros.Medico', on_delete=models.PROTECT, null=True, related_name='clinical_consultations',
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    reason = models.TextField(blank=True)
    diagnosis = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    antecedents = models.TextField(null=True, blank=True)
    findings = models.TextField(null=True, blank=True)
    plan = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at', '-id']
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(appointment_record__isnull=True, patient_record__isnull=True,
                             clinician_record__isnull=True)
                    | models.Q(appointment_record__isnull=False, patient_record__isnull=False,
                               clinician_record__isnull=False, appointment_record=models.F('appointment_id'),
                               patient_record=models.F('patient_id'))
                ),
                name='consultation_verified_links_consistent',
            ),
            models.CheckConstraint(condition=models.Q(status__in=['BORRADOR', 'CERRADA']), name='consultation_status_valid'),
            models.CheckConstraint(
                condition=models.Q(status='BORRADOR') | (~models.Q(reason='') & ~models.Q(diagnosis='')),
                name='consultation_closed_requires_reason_diagnosis',
            ),
            models.CheckConstraint(
                condition=models.Q(status='BORRADOR') | models.Q(closed_at__isnull=False),
                name='consultation_closed_requires_timestamp',
            ),
        ]


class ConsultationAmendment(models.Model):
    consultation = models.ForeignKey(Consultation, on_delete=models.PROTECT, related_name='amendments')
    reason = models.TextField()
    text = models.TextField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(reason='') & ~models.Q(text=''),
                name='amendment_reason_text_required',
            ),
        ]


class Prescription(models.Model):
    consultation = models.ForeignKey(Consultation, on_delete=models.PROTECT, related_name='prescriptions')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']


class PrescriptionItem(models.Model):
    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE, related_name='items')
    medication = models.CharField(max_length=200)
    dose = models.CharField(max_length=120)
    frequency = models.CharField(max_length=120)
    duration = models.CharField(max_length=120)
    administration_route = models.CharField(max_length=120, null=True, blank=True)
    quantity = models.PositiveIntegerField()

    class Meta:
        ordering = ['id']
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name='prescription_item_quantity_positive'),
            models.CheckConstraint(
                condition=~models.Q(medication='') & ~models.Q(dose='') & ~models.Q(frequency='') & ~models.Q(duration=''),
                name='prescription_item_fields_required',
            ),
        ]


class MedicalOrder(models.Model):
    consultation = models.ForeignKey(Consultation, on_delete=models.PROTECT, related_name='medical_orders')
    order_type = models.CharField(max_length=40)
    description = models.TextField(blank=True)
    studies = models.TextField(blank=True)
    indications = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']
        constraints = [
            models.CheckConstraint(condition=~models.Q(order_type=''), name='medical_order_type_required'),
            models.CheckConstraint(
                condition=~models.Q(description='') | ~models.Q(studies=''),
                name='medical_order_description_or_studies_required',
            ),
        ]


class Certificate(models.Model):
    class Status(models.TextChoices):
        ISSUED = 'EMITIDO', 'Emitido'
        VOIDED = 'ANULADO', 'Anulado'

    consultation = models.ForeignKey(Consultation, on_delete=models.PROTECT, related_name='certificates')
    code = models.CharField(max_length=64, unique=True, default=generate_certificate_code, editable=False)
    description = models.TextField()
    rest_start_date = models.DateField()
    rest_end_date = models.DateField()
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    issued_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ISSUED)
    annulled_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    annulled_at = models.DateTimeField(null=True, blank=True)
    annulment_reason = models.TextField(blank=True)

    class Meta:
        ordering = ['issued_at', 'id']
        constraints = [
            models.CheckConstraint(condition=models.Q(status__in=['EMITIDO', 'ANULADO']), name='certificate_status_valid'),
            models.CheckConstraint(
                condition=models.Q(rest_end_date__gte=models.F('rest_start_date')),
                name='certificate_rest_range_valid',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(status='EMITIDO', annulled_by__isnull=True, annulled_at__isnull=True, annulment_reason='')
                    | (models.Q(status='ANULADO', annulled_by__isnull=False, annulled_at__isnull=False) & ~models.Q(annulment_reason=''))
                ),
                name='certificate_void_consistency',
            ),
        ]
