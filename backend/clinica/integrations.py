from django.apps import apps


class IntegrationError(RuntimeError):
    pass


def _external_model(app_label, model_name):
    try:
        return apps.get_model(app_label, model_name)
    except LookupError as exc:
        raise IntegrationError(
            f"La app '{app_label}' no está instalada o no expone el modelo '{model_name}'."
        ) from exc


def get_appointment(appointment_id):
    return _external_model('agenda', 'Appointment').objects.get(pk=appointment_id)


def mark_appointment_attended(appointment_id):
    appointment = get_appointment(appointment_id)
    appointment.status = 'ATENDIDA'
    appointment.save(update_fields=['status'])
    return appointment


def get_patient(patient_id):
    return _external_model('registros', 'Patient').objects.get(pk=patient_id)
