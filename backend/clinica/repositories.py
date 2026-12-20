from django.db.models import F, Q

from .models import Certificate, Consultation, ConsultationAmendment, MedicalOrder, Prescription, PrescriptionItem


def consultations():
    return Consultation.objects.all()


def consultation_by_id(pk):
    return consultations().get(pk=pk)


def lock_consultation(pk):
    return consultations().select_for_update().get(pk=pk)


def consultation_by_appointment(appointment_id):
    return consultations().get(appointment_record_id=appointment_id)


def create_consultation(**data):
    return Consultation.objects.create(**data)


def linked_patient_consultations(patient_id):
    return consultations().filter(
        patient_record_id=patient_id, appointment_record__paciente_id=F('patient_record_id'),
    )


def patient_history(patient_id):
    return linked_patient_consultations(patient_id).prefetch_related('amendments').order_by('created_at', 'id')


def visible_patient_history(history, doctor_id):
    return history.filter(Q(status=Consultation.Status.CLOSED) | Q(doctor_id=doctor_id))


def doctor_has_patient(doctor_id, patient_id):
    return linked_patient_consultations(patient_id).filter(doctor_id=doctor_id).exists()


def amendments(consultation_id):
    return ConsultationAmendment.objects.filter(consultation_id=consultation_id).order_by('created_at', 'id')


def create_amendment(**data):
    return ConsultationAmendment.objects.create(**data)


def prescriptions(consultation_id):
    return Prescription.objects.filter(consultation_id=consultation_id).order_by('created_at', 'id')


def prescription_by_id(pk):
    return Prescription.objects.select_related('consultation').prefetch_related('items').get(pk=pk)


def doctor_prescriptions(doctor_id):
    return (
        Prescription.objects.filter(consultation__doctor_id=doctor_id)
        .select_related('consultation')
        .prefetch_related('items')
        .order_by('created_at', 'id')
    )


def all_prescriptions():
    return Prescription.objects.select_related('consultation').prefetch_related('items').order_by('created_at', 'id')


def create_prescription(**data):
    return Prescription.objects.create(**data)


def create_prescription_item(**data):
    return PrescriptionItem.objects.create(**data)


def medical_orders(consultation_id):
    return (
        MedicalOrder.objects.filter(consultation_id=consultation_id)
        .select_related('consultation')
        .order_by('created_at', 'id')
    )


def medical_order_by_id(pk):
    return MedicalOrder.objects.select_related('consultation').get(pk=pk)


def doctor_medical_orders(doctor_id):
    return (
        MedicalOrder.objects.filter(consultation__doctor_id=doctor_id)
        .select_related('consultation')
        .order_by('created_at', 'id')
    )


def all_medical_orders():
    return MedicalOrder.objects.select_related('consultation').order_by('created_at', 'id')


def create_medical_order(**data):
    return MedicalOrder.objects.create(**data)


def certificates(consultation_id):
    return (
        Certificate.objects.filter(consultation_id=consultation_id)
        .select_related('consultation')
        .order_by('issued_at', 'id')
    )


def certificate_by_id(pk):
    return Certificate.objects.select_related('consultation').get(pk=pk)


def lock_certificate(pk):
    return Certificate.objects.select_for_update().select_related('consultation').get(pk=pk)


def doctor_certificates(doctor_id):
    return (
        Certificate.objects.filter(consultation__doctor_id=doctor_id)
        .select_related('consultation')
        .order_by('issued_at', 'id')
    )


def all_certificates():
    return Certificate.objects.select_related('consultation').order_by('issued_at', 'id')


def create_certificate(**data):
    return Certificate.objects.create(**data)
