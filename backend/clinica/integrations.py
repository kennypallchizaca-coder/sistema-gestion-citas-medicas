from agenda.models import Cita
from registros.models import Paciente


class IntegrationError(RuntimeError):
    pass


class ClinicalAppointment:
    """Map Agenda's model to the clinical service's appointment contract."""

    def __init__(self, cita):
        self.cita = cita

    @property
    def clinician_id(self):
        return self.cita.medico_id

    @property
    def patient_id(self):
        return self.cita.paciente_id

    @property
    def doctor_id(self):
        return self.cita.medico.usuario_id

    @property
    def status(self):
        return self.cita.estado

    @status.setter
    def status(self, value):
        self.cita.estado = value

    def save_status(self):
        self.cita.save(update_fields=['estado'])


def get_appointment(appointment_id):
    cita = Cita.objects.select_related('medico').select_for_update(of=('self',)).get(pk=appointment_id)
    return ClinicalAppointment(cita)


def mark_appointment_attended(appointment_id, *, doctor_id, patient_id, clinician_id):
    appointment = get_appointment(appointment_id)
    if (appointment.doctor_id, appointment.patient_id, appointment.clinician_id) != (
        doctor_id, patient_id, clinician_id,
    ):
        raise IntegrationError('La asignación de esta cita cambió.')
    if appointment.status != Cita.Estado.PENDIENTE:
        raise IntegrationError('Solo se puede atender una cita pendiente.')
    appointment.status = Cita.Estado.ATENDIDA
    appointment.save_status()
    return appointment


def get_patient(patient_id):
    return Paciente.objects.get(pk=patient_id)
