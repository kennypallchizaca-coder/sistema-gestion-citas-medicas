from .models import Certificate, Consultation, ConsultationAmendment, MedicalOrder, Prescription, PrescriptionItem


def consultations():
    return Consultation.objects.all()


def consultation_by_id(pk):
    return consultations().get(pk=pk)


def lock_consultation(pk):
    return consultations().select_for_update().get(pk=pk)


def consultation_by_appointment(appointment_id):
    return consultations().get(appointment_id=appointment_id)


def create_consultation(**data):
    return Consultation.objects.create(**data)


def patient_history(patient_id):
    return consultations().filter(patient_id=patient_id).prefetch_related('amendments').order_by('created_at', 'id')


def doctor_has_patient(doctor_id, patient_id):
    return consultations().filter(doctor_id=doctor_id, patient_id=patient_id).exists()


def amendments(consultation_id):
    return ConsultationAmendment.objects.filter(consultation_id=consultation_id).order_by('created_at', 'id')


def create_amendment(**data):
    return ConsultationAmendment.objects.create(**data)


def prescriptions(consultation_id):
    return Prescription.objects.filter(consultation_id=consultation_id).order_by('created_at', 'id')


def medical_orders(consultation_id):
    return MedicalOrder.objects.filter(consultation_id=consultation_id).order_by('created_at', 'id')


def certificates(consultation_id):
    return Certificate.objects.filter(consultation_id=consultation_id).order_by('issued_at', 'id')
