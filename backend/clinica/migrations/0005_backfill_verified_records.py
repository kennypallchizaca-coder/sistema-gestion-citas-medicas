from django.db import migrations


def link_existing_consultations(apps, schema_editor):
    Consultation = apps.get_model('clinica', 'Consultation')
    Cita = apps.get_model('agenda', 'Cita')
    using = schema_editor.connection.alias
    consultations = Consultation.objects.using(using).all()
    appointments = Cita.objects.using(using).select_related('medico')
    batch = []
    for consultation in consultations.iterator(chunk_size=500):
        # The isolated legacy seed's IDs never represented actual records.
        if (consultation.appointment_id == 9001 and consultation.patient_id == 9001
                and consultation.reason == 'Control ficticio de seguimiento'):
            continue
        appointment = appointments.filter(
            pk=consultation.appointment_id, paciente_id=consultation.patient_id,
            medico__usuario_id=consultation.doctor_id,
        ).first()
        if appointment is None:
            continue
        consultation.appointment_record_id = appointment.pk
        consultation.patient_record_id = appointment.paciente_id
        consultation.clinician_record_id = appointment.medico_id
        batch.append(consultation)
        if len(batch) == 500:
            consultations.bulk_update(batch, ['appointment_record', 'patient_record', 'clinician_record'])
            batch.clear()
    if batch:
        consultations.bulk_update(batch, ['appointment_record', 'patient_record', 'clinician_record'])


class Migration(migrations.Migration):
    dependencies = [('clinica', '0004_link_verified_records')]
    operations = [migrations.RunPython(link_existing_consultations, migrations.RunPython.noop)]
