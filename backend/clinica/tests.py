import os
from datetime import date, timedelta
from io import StringIO
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase
from core.models import AuditEvent, Profile
from . import integrations, repositories as repo, services
from .models import Certificate, Consultation, ConsultationAmendment, MedicalOrder, Prescription, PrescriptionItem


def clinical_fixture(appointment_id, patient_id, doctor_id):
    from agenda.models import Cita
    from registros.models import Medico, Paciente

    patient, _ = Paciente.objects.get_or_create(
        pk=patient_id,
        defaults={'tipo_documento': 'PASAPORTE', 'numero_documento': 'TEST-' + str(patient_id),
                  'nombres': 'Paciente ficticio', 'fecha_nacimiento': date(1990, 1, 1)},
    )
    doctor, _ = Medico.objects.get_or_create(
        usuario_id=doctor_id,
        defaults={'documento': 'TEST-' + str(doctor_id), 'nombres': 'Médico ficticio',
                  'rol': 'Médico', 'especialidad': 'General',
                  'identificador_profesional': 'TEST-' + str(doctor_id)},
    )
    start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(hours=appointment_id)
    cita = Cita.objects.create(pk=appointment_id, paciente=patient, medico=doctor, inicio=start,
                               fin=start+timedelta(minutes=30), duracion_minutos=30, motivo='Ejemplo')
    return {
        'appointment_record_id': cita.pk, 'patient_record_id': patient.pk,
        'clinician_record_id': doctor.pk,
    }


class ConsultationModelTests(TestCase):
    def test_create_and_query_consultation(self):
        doctor = get_user_model().objects.create_user(username='medico-modelo')
        linked = clinical_fixture(1001, 10, doctor.pk)
        created = repo.create_consultation(appointment_id=1001, patient_id=10, doctor_id=doctor.pk,
                                           reason='Dolor torácico', **linked)
        found = repo.consultation_by_id(created.pk)
        self.assertEqual(found.appointment_id, 1001)
        self.assertEqual(found.patient_id, 10)
        self.assertEqual(found.doctor_id, doctor.pk)
        self.assertEqual(found.status, Consultation.Status.DRAFT)
        self.assertEqual(list(repo.patient_history(10)), [found])

    def test_one_consultation_per_appointment(self):
        doctor = get_user_model().objects.create_user(username='doctor-cita-unica')
        links = clinical_fixture(2001, 1, doctor.pk)
        repo.create_consultation(appointment_id=2001, patient_id=1, doctor_id=doctor.pk, **links)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                repo.create_consultation(appointment_id=2001, patient_id=1, doctor_id=doctor.pk, **links)

    def test_closed_consultation_requires_reason_diagnosis_and_timestamp(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Consultation.objects.create(appointment_id=3001, patient_id=1, doctor_id=2, status=Consultation.Status.CLOSED)
        closed = Consultation.objects.create(
            appointment_id=3002,
            patient_id=1,
            doctor_id=2,
            status=Consultation.Status.CLOSED,
            reason='Control',
            diagnosis='Sano',
            closed_at=timezone.now(),
        )
        self.assertEqual(repo.consultation_by_id(closed.pk), closed)


class CertificateModelTests(TestCase):
    def setUp(self):
        self.doctor = get_user_model().objects.create_user(username='doctor', password='Example-password-587!')
        self.consultation = repo.create_consultation(
            appointment_id=4001,
            patient_id=5,
            doctor_id=self.doctor.pk,
            status=Consultation.Status.CLOSED,
            reason='Control',
            diagnosis='Sano',
            closed_at=timezone.now(),
        )

    def test_certificate_code_is_unique_and_not_predictable(self):
        first = Certificate.objects.create(
            consultation=self.consultation,
            description='Reposo por gripe',
            rest_start_date=date(2026, 12, 19),
            rest_end_date=date(2026, 12, 22),
            issued_by=self.doctor,
        )
        second = Certificate.objects.create(
            consultation=self.consultation,
            description='Reposo por gripe',
            rest_start_date=date(2026, 12, 19),
            rest_end_date=date(2026, 12, 22),
            issued_by=self.doctor,
        )
        self.assertNotEqual(first.code, second.code)
        self.assertNotEqual(first.code, str(first.pk))
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Certificate.objects.create(
                    consultation=self.consultation,
                    code=first.code,
                    description='Duplicado',
                    rest_start_date=date(2026, 12, 19),
                    rest_end_date=date(2026, 12, 20),
                    issued_by=self.doctor,
                )

    def test_certificate_rejects_inverted_rest_range(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Certificate.objects.create(
                    consultation=self.consultation,
                    description='Rango inválido',
                    rest_start_date=date(2026, 12, 22),
                    rest_end_date=date(2026, 12, 19),
                    issued_by=self.doctor,
                )


class IntegrationTests(APITestCase):
    def setUp(self):
        from agenda.models import Cita
        from registros.models import Medico, Paciente

        actor = get_user_model().objects.create_user(pk=200001, username='medico-integracion')
        Profile.objects.create(user=actor, role='DOCTOR')
        # The clinician's account ID is distinct from the doctor record's ID.
        Medico.objects.create(documento='ficticio-1', nombres='Otro médico',
                              rol='Médico', especialidad='General', identificador_profesional='demo-a')
        medico = Medico.objects.create(documento='ficticio-2', nombres='Médico ficticio',
                                      rol='Médico', especialidad='General',
                                      identificador_profesional='demo-b', usuario=actor)
        self.assertNotEqual(actor.pk, medico.pk)
        paciente = Paciente.objects.create(tipo_documento='PASAPORTE', numero_documento='DEMO-01',
                                           nombres='Paciente ficticio', fecha_nacimiento=date(1990, 1, 1))
        inicio = timezone.now()
        self.cita = Cita.objects.create(medico=medico, paciente=paciente, inicio=inicio,
                                        fin=inicio+timedelta(minutes=30), duracion_minutos=30,
                                        motivo='Control ficticio')
        self.client.force_authenticate(actor)
        self.url = '/api/clinica/consultations/'

    def crear_consulta(self):
        res = self.client.post(self.url, {'appointment_id': self.cita.pk}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        return res.data['id']

    def cerrar(self, pk):
        return self.client.post(f'{self.url}{pk}/close/',
                                {'reason': 'Control', 'diagnosis': 'Dato ficticio',
                                 'antecedents': 'Ficticios', 'findings': 'Ficticios', 'plan': 'Ficticio'},
                                format='json')

    def test_created_consultation_protects_real_appointment_and_verified_patient(self):
        from django.db.models import ProtectedError
        pk = self.crear_consulta()
        consultation = Consultation.objects.get(pk=pk)
        self.assertEqual(getattr(consultation, 'appointment_record_id', None), self.cita.pk)
        self.assertEqual(consultation.patient_record_id, self.cita.paciente_id)
        self.assertEqual(consultation.clinician_record_id, self.cita.medico_id)
        with self.assertRaises(ProtectedError):
            self.cita.delete()

    def test_cannot_close_an_unverified_legacy_consultation(self):
        legacy = Consultation.objects.create(
            appointment_id=self.cita.pk, patient_id=self.cita.paciente_id,
            doctor_id=self.cita.medico.usuario_id, reason='Borrador histórico sin enlace verificado',
        )
        result = self.cerrar(legacy.pk)
        self.assertEqual(result.status_code, 409, result.content)
        legacy.refresh_from_db()
        self.cita.refresh_from_db()
        self.assertEqual(legacy.status, Consultation.Status.DRAFT)
        self.assertEqual(self.cita.estado, 'PENDIENTE')
        self.assertFalse(AuditEvent.objects.filter(action='CONSULTATION_CLOSED').exists())

    def test_legacy_numeric_collision_does_not_block_a_real_appointment(self):
        Consultation.objects.create(
            appointment_id=self.cita.pk, patient_id=self.cita.paciente_id+10000,
            doctor_id=self.cita.medico.usuario_id, reason='Demo legacy no vinculada',
        )
        pk = self.crear_consulta()
        self.assertEqual(Consultation.objects.get(pk=pk).appointment_record_id, self.cita.pk)

    def test_unverified_legacy_note_is_not_associated_with_current_patient(self):
        pk = self.crear_consulta()
        self.assertEqual(self.cerrar(pk).status_code, 200)
        legacy = Consultation.objects.create(
            appointment_id=self.cita.pk+10000, patient_id=self.cita.paciente_id,
            doctor_id=self.cita.medico.usuario_id, reason='Dato legado no verificado',
            diagnosis='Ficticio', status=Consultation.Status.CLOSED, closed_at=timezone.now(),
        )
        url = f'/api/clinica/patients/{self.cita.paciente_id}/history/'
        result = self.client.get(url)
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual([consultation['id'] for consultation in result.data], [pk])
        self.assertTrue(Consultation.objects.filter(pk=legacy.pk).exists())

    def test_close_requires_all_distinct_clinical_fields(self):
        pk = self.crear_consulta()
        subset = {'reason': 'Control', 'diagnosis': 'Diagnóstico ficticio'}
        url = f'{self.url}{pk}/close/'
        result = self.client.post(url, subset, format='json')
        self.assertEqual(result.status_code, 400, result.data)
        for key in ('antecedents', 'findings', 'plan'):
            self.assertIn(key, result.data)
        self.cita.refresh_from_db()
        self.assertEqual(self.cita.estado, 'PENDIENTE')
        self.assertFalse(AuditEvent.objects.filter(action='CONSULTATION_CLOSED').exists())
        expected = {'antecedents': 'Sin antecedentes referidos', 'findings': 'Hallazgo ficticio',
                    'plan': 'Plan ficticio'}
        result = self.client.post(url, {**subset, **expected}, format='json')
        self.assertEqual(result.status_code, 200, result.data)
        consultation = Consultation.objects.get(pk=pk)
        for key, value in expected.items():
            self.assertEqual(getattr(consultation, key), value)
            self.assertEqual(result.data[key], value)

    def test_history_records_successful_access_only(self):
        self.crear_consulta()
        url = f'/api/clinica/patients/{self.cita.paciente_id}/history/'
        other = get_user_model().objects.create_user(username='sin-relacion-clinica')
        Profile.objects.create(user=other, role='DOCTOR')
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertFalse(AuditEvent.objects.filter(action='CLINICAL_HISTORY_ACCESSED').exists())
        doctor = self.cita.medico.usuario
        self.client.force_authenticate(doctor)
        self.assertEqual(self.client.get(url).status_code, 200)
        audit = AuditEvent.objects.get(action='CLINICAL_HISTORY_ACCESSED')
        self.assertEqual(audit.actor_id, doctor.pk)
        self.assertEqual(audit.entity_id, str(self.cita.paciente_id))
        self.assertEqual(audit.details, {})

    def test_prescription_requires_administration_route(self):
        pk = self.crear_consulta()
        self.assertEqual(self.cerrar(pk).status_code, 200)
        item = {'medication': 'Medicamento ficticio', 'dose': 'Dosis ficticia',
                'frequency': 'Frecuencia ficticia', 'duration': 'Duración ficticia', 'quantity': 1}
        url = f'{self.url}{pk}/prescriptions/'
        result = self.client.post(url, {'items': [item]}, format='json')
        self.assertEqual(result.status_code, 400, result.data)
        self.assertIn('administration_route', result.data['items'][0])
        self.assertFalse(Prescription.objects.exists())
        item['administration_route'] = 'Oral (ejemplo ficticio)'
        result = self.client.post(url, {'items': [item]}, format='json')
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(result.data['items'][0]['administration_route'], item['administration_route'])

    def test_timeline_combines_records_in_event_time_order(self):
        pk = self.crear_consulta()
        self.assertEqual(self.cerrar(pk).status_code, 200)
        prescription = Prescription.objects.create(consultation_id=pk)
        certificate = Certificate.objects.create(
            consultation_id=pk, description='Ficticio', rest_start_date=date(2026, 12, 19),
            rest_end_date=date(2026, 12, 20), issued_by=self.cita.medico.usuario,
        )
        order = MedicalOrder.objects.create(consultation_id=pk, order_type='LAB', description='Ficticia')
        amendment = ConsultationAmendment.objects.create(
            consultation_id=pk, reason='Nota ficticia', text='Prueba', author=self.cita.medico.usuario,
        )
        timestamp = timezone.now()
        for record, field, offset in (
            (Consultation.objects.get(pk=pk), 'closed_at', 5), (order, 'created_at', 4),
            (prescription, 'created_at', 3), (amendment, 'created_at', 2), (certificate, 'issued_at', 1),
        ):
            type(record).objects.filter(pk=record.pk).update(**{field: timestamp - timedelta(days=offset)})
        url = f'/api/clinica/patients/{self.cita.paciente_id}/history/timeline/'
        result = self.client.get(url)
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual([event['type'] for event in result.data],
                         ['CONSULTATION', 'MEDICAL_ORDER', 'PRESCRIPTION', 'AMENDMENT', 'CERTIFICATE'])
        self.assertEqual([event['consultation_id'] for event in result.data], [pk] * 5)
        self.assertEqual(result.data[1]['medical_order']['description'], 'Ficticia')
        receptionist = get_user_model().objects.create_user(username='recepcion-timeline')
        Profile.objects.create(user=receptionist, role='RECEPTION')
        self.client.force_authenticate(receptionist)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_cerrar_consulta_actualiza_la_cita_real(self):
        pk = self.crear_consulta()
        res = self.cerrar(pk)
        self.assertEqual(res.status_code, 200, res.data)
        self.cita.refresh_from_db()
        self.assertEqual(self.cita.estado, 'ATENDIDA')
        self.assertEqual(Consultation.objects.get(pk=pk).patient_id, self.cita.paciente_id)
        self.assertEqual(integrations.get_patient(self.cita.paciente_id).pk, self.cita.paciente_id)

    def test_cancelar_despues_del_borrador_impide_el_cierre(self):
        pk = self.crear_consulta()
        self.cita.estado = 'CANCELADA'
        self.cita.save(update_fields=['estado'])
        self.assertEqual(self.cerrar(pk).status_code, 409)
        self.assertEqual(Consultation.objects.get(pk=pk).status, Consultation.Status.DRAFT)
        self.assertFalse(AuditEvent.objects.filter(action='CONSULTATION_CLOSED').exists())

    def test_cita_inexistente_no_abre_consulta(self):
        res = self.client.post(self.url, {'appointment_id': self.cita.pk+1000}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('appointment_id', res.data)


class FakeAppointment:
    def __init__(self, pk=101, patient_id=55, doctor_id=1, status='PENDIENTE'):
        self.pk = pk
        self.id = pk
        self.patient_id = patient_id
        self.doctor_id = doctor_id
        self.status = status
        self.save_calls = 0

    def save_status(self):
        self.save_calls += 1


class ConsultationApiTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.doctor = user_model.objects.create_user(username='doctor', password='Example-password-587!')
        Profile.objects.create(user=self.doctor, role='DOCTOR')
        self.other_doctor = user_model.objects.create_user(username='other', password='Example-password-587!')
        Profile.objects.create(user=self.other_doctor, role='DOCTOR')
        self.admin = user_model.objects.create_user(username='admin', password='Example-password-587!')
        Profile.objects.create(user=self.admin, role='ADMIN')
        self.reception = user_model.objects.create_user(username='reception', password='Example-password-587!')
        Profile.objects.create(user=self.reception, role='RECEPTION')
        self.cashier = user_model.objects.create_user(username='cashier', password='Example-password-587!')
        Profile.objects.create(user=self.cashier, role='CASHIER')
        self.appointment = FakeAppointment(pk=101, patient_id=55, doctor_id=self.doctor.pk)
        self.appointment.clinician_id = clinical_fixture(101, 55, self.doctor.pk)['clinician_record_id']
        patcher = patch('clinica.integrations.get_appointment', return_value=self.appointment)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.base = '/api/clinica/consultations/'

    def create_draft(self, **payload):
        self.client.force_authenticate(self.doctor)
        data = {'appointment_id': 101}
        data.update(payload)
        return self.client.post(self.base, data)

    def close(self, pk, **payload):
        data = {'reason': 'Dolor de cabeza', 'diagnosis': 'Cefalea tensional',
                'antecedents': 'Ficticios', 'findings': 'Ficticios', 'plan': 'Ficticio'}
        data.update(payload)
        return self.client.post(f'{self.base}{pk}/close/', data)

    def test_create_draft_edit_and_get(self):
        response = self.create_draft(reason='Inicial', notes='Notas')
        self.assertEqual(response.status_code, 201)
        consultation = Consultation.objects.get(pk=response.data['id'])
        self.assertEqual(consultation.status, Consultation.Status.DRAFT)
        self.assertEqual(consultation.patient_id, 55)
        self.assertEqual(consultation.doctor_id, self.doctor.pk)
        self.assertEqual(response.data['appointment_id'], 101)

        response = self.client.patch(
            f'{self.base}{consultation.pk}/',
            {'reason': 'Actualizado', 'diagnosis': 'Pendiente', 'notes': 'Otra nota'},
        )
        self.assertEqual(response.status_code, 200)
        consultation.refresh_from_db()
        self.assertEqual(consultation.reason, 'Actualizado')
        self.assertEqual(consultation.diagnosis, 'Pendiente')
        self.assertEqual(consultation.notes, 'Otra nota')

        response = self.client.get(f'{self.base}{consultation.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], Consultation.Status.DRAFT)

    def test_authorized_close_marks_appointment_attended_and_audits(self):
        consultation = Consultation.objects.get(pk=self.create_draft().data['id'])
        response = self.close(consultation.pk)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], Consultation.Status.CLOSED)
        self.assertIsNotNone(response.data['closed_at'])

        consultation.refresh_from_db()
        self.assertEqual(consultation.status, Consultation.Status.CLOSED)
        self.assertIsNotNone(consultation.closed_at)
        self.assertEqual(consultation.reason, 'Dolor de cabeza')
        self.assertEqual(consultation.diagnosis, 'Cefalea tensional')
        self.assertEqual(self.appointment.status, 'ATENDIDA')
        self.assertEqual(self.appointment.save_calls, 1)

        event = AuditEvent.objects.get()
        self.assertEqual(event.actor, self.doctor)
        self.assertEqual(event.action, 'CONSULTATION_CLOSED')
        self.assertEqual(event.entity, 'consultation')
        self.assertEqual(event.entity_id, str(consultation.pk))
        self.assertEqual(event.details['appointment_id'], 101)

    def test_foreign_doctor_gets_403(self):
        consultation = Consultation.objects.get(pk=self.create_draft().data['id'])
        self.client.force_authenticate(self.other_doctor)
        self.assertEqual(self.client.get(f'{self.base}{consultation.pk}/').status_code, 403)
        self.assertEqual(self.client.patch(f'{self.base}{consultation.pk}/', {'reason': 'X'}).status_code, 403)
        self.assertEqual(self.close(consultation.pk).status_code, 403)
        self.assertEqual(self.client.post(self.base, {'appointment_id': 101}).status_code, 403)
        consultation.refresh_from_db()
        self.assertEqual(consultation.status, Consultation.Status.DRAFT)
        self.assertEqual(AuditEvent.objects.count(), 0)

    def test_reception_and_cashier_always_get_403(self):
        consultation = Consultation.objects.get(pk=self.create_draft().data['id'])
        for user in (self.reception, self.cashier):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.post(self.base, {'appointment_id': 101}).status_code, 403)
            self.assertEqual(self.client.get(f'{self.base}{consultation.pk}/').status_code, 403)
            self.assertEqual(self.client.patch(f'{self.base}{consultation.pk}/', {'notes': 'X'}).status_code, 403)
            self.assertEqual(self.close(consultation.pk).status_code, 403)
        consultation.refresh_from_db()
        self.assertEqual(consultation.status, Consultation.Status.DRAFT)

    def test_unauthenticated_requests_get_401(self):
        consultation = Consultation.objects.get(pk=self.create_draft().data['id'])
        anonymous = APIClient()
        self.assertEqual(anonymous.post(self.base, {'appointment_id': 101}).status_code, 401)
        self.assertEqual(anonymous.get(f'{self.base}{consultation.pk}/').status_code, 401)
        self.assertEqual(anonymous.patch(f'{self.base}{consultation.pk}/', {'notes': 'X'}).status_code, 401)
        self.assertEqual(anonymous.post(f'{self.base}{consultation.pk}/close/', {'reason': 'A', 'diagnosis': 'B'}).status_code, 401)

    def test_admin_is_read_only(self):
        consultation = Consultation.objects.get(pk=self.create_draft().data['id'])
        self.assertEqual(self.close(consultation.pk).status_code, 200)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(f'{self.base}{consultation.pk}/').status_code, 200)
        self.assertEqual(self.client.post(self.base, {'appointment_id': 101}).status_code, 403)
        self.assertEqual(self.client.patch(f'{self.base}{consultation.pk}/', {'notes': 'X'}).status_code, 403)
        self.assertEqual(self.close(consultation.pk).status_code, 403)

    def test_edit_closed_consultation_is_rejected(self):
        consultation = Consultation.objects.get(pk=self.create_draft().data['id'])
        self.assertEqual(self.close(consultation.pk).status_code, 200)
        response = self.client.patch(f'{self.base}{consultation.pk}/', {'reason': 'Cambio'})
        self.assertIn(response.status_code, (400, 409))
        self.assertEqual(response.status_code, 409)
        consultation.refresh_from_db()
        self.assertEqual(consultation.reason, 'Dolor de cabeza')

    def test_double_close_is_rejected(self):
        consultation = Consultation.objects.get(pk=self.create_draft().data['id'])
        self.assertEqual(self.close(consultation.pk).status_code, 200)
        response = self.close(consultation.pk)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(AuditEvent.objects.count(), 1)
        self.assertEqual(self.appointment.save_calls, 1)

    def test_validation_errors_are_reported_per_field(self):
        self.client.force_authenticate(self.doctor)
        response = self.client.post(self.base, {})
        self.assertEqual(response.status_code, 400)
        self.assertIn('appointment_id', response.data)
        consultation = Consultation.objects.get(pk=self.create_draft().data['id'])
        response = self.client.post(f'{self.base}{consultation.pk}/close/', {})
        self.assertEqual(response.status_code, 400)
        for field in ('reason', 'diagnosis'):
            self.assertIn(field, response.data)
            self.assertIsInstance(response.data[field], list)
        response = self.client.post(f'{self.base}{consultation.pk}/close/', {'reason': '   ', 'diagnosis': ''})
        self.assertEqual(response.status_code, 400)
        self.assertIn('reason', response.data)
        self.assertIn('diagnosis', response.data)

    def test_uniqueness_per_appointment(self):
        self.assertEqual(self.create_draft().status_code, 201)
        response = self.create_draft()
        self.assertEqual(response.status_code, 400)
        self.assertIn('appointment_id', response.data)
        self.assertEqual(Consultation.objects.filter(appointment_id=101).count(), 1)

    def test_rollback_when_audit_fails(self):
        consultation = Consultation.objects.get(pk=self.create_draft().data['id'])
        with patch('core.repositories.audit', side_effect=RuntimeError('synthetic audit failure')):
            with self.assertRaises(RuntimeError):
                services.close_consultation(self.doctor, consultation.pk, 'Motivo', 'Diagnóstico', 'Antecedentes', 'Hallazgos', 'Plan')
        consultation.refresh_from_db()
        self.assertEqual(consultation.status, Consultation.Status.DRAFT)
        self.assertIsNone(consultation.closed_at)
        self.assertEqual(self.appointment.status, 'PENDIENTE')
        self.assertEqual(AuditEvent.objects.count(), 0)

    def test_rollback_when_appointment_update_fails(self):
        consultation = Consultation.objects.get(pk=self.create_draft().data['id'])
        with patch('clinica.integrations.mark_appointment_attended', side_effect=RuntimeError('synthetic agenda failure')):
            with self.assertRaises(RuntimeError):
                services.close_consultation(self.doctor, consultation.pk, 'Motivo', 'Diagnóstico', 'Antecedentes', 'Hallazgos', 'Plan')
        consultation.refresh_from_db()
        self.assertEqual(consultation.status, Consultation.Status.DRAFT)
        self.assertIsNone(consultation.closed_at)
        self.assertEqual(self.appointment.status, 'PENDIENTE')
        self.assertEqual(AuditEvent.objects.count(), 0)


class AmendmentAndHistoryApiTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.doctor = user_model.objects.create_user(username='doctor', password='Example-password-587!')
        Profile.objects.create(user=self.doctor, role='DOCTOR')
        self.other_doctor = user_model.objects.create_user(username='other', password='Example-password-587!')
        Profile.objects.create(user=self.other_doctor, role='DOCTOR')
        self.admin = user_model.objects.create_user(username='admin', password='Example-password-587!')
        Profile.objects.create(user=self.admin, role='ADMIN')
        self.reception = user_model.objects.create_user(username='reception', password='Example-password-587!')
        Profile.objects.create(user=self.reception, role='RECEPTION')
        self.cashier = user_model.objects.create_user(username='cashier', password='Example-password-587!')
        Profile.objects.create(user=self.cashier, role='CASHIER')
        self.base = '/api/clinica/'

    def make_consultation(self, appointment_id, patient_id, doctor, status=Consultation.Status.CLOSED, created_at=None):
        data = {
            **clinical_fixture(appointment_id, patient_id, doctor.pk),
            'appointment_id': appointment_id,
            'patient_id': patient_id,
            'doctor_id': doctor.pk,
            'reason': 'Dolor de cabeza',
            'diagnosis': 'Cefalea tensional',
            'notes': 'Notas originales',
        }
        if status == Consultation.Status.CLOSED:
            data.update(status=Consultation.Status.CLOSED, closed_at=timezone.now())
        consultation = repo.create_consultation(**data)
        if created_at is not None:
            Consultation.objects.filter(pk=consultation.pk).update(created_at=created_at)
            consultation.refresh_from_db()
        return consultation

    def amend(self, pk, **payload):
        data = {'reason': 'Corrección', 'text': 'Texto corregido'}
        data.update(payload)
        return self.client.post(f'{self.base}consultations/{pk}/amendments/', data)

    def test_authorized_amendment_preserves_original_and_audits(self):
        consultation = self.make_consultation(501, 55, self.doctor)
        original = {
            'status': consultation.status,
            'reason': consultation.reason,
            'diagnosis': consultation.diagnosis,
            'notes': consultation.notes,
            'closed_at': consultation.closed_at,
            'updated_at': consultation.updated_at,
        }
        self.client.force_authenticate(self.doctor)
        response = self.amend(consultation.pk, reason='Aclara diagnóstico', text='Paciente refiere...')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['consultation_id'], consultation.pk)
        self.assertEqual(response.data['reason'], 'Aclara diagnóstico')
        self.assertEqual(response.data['text'], 'Paciente refiere...')
        self.assertEqual(response.data['author_id'], self.doctor.pk)
        self.assertIsNotNone(response.data['created_at'])

        consultation.refresh_from_db()
        for field, value in original.items():
            self.assertEqual(getattr(consultation, field), value)

        first = ConsultationAmendment.objects.get(pk=response.data['id'])
        self.assertEqual(first.author, self.doctor)
        self.assertEqual(consultation.amendments.count(), 1)

        event = AuditEvent.objects.get()
        self.assertEqual(event.actor, self.doctor)
        self.assertEqual(event.action, 'CONSULTATION_AMENDED')
        self.assertEqual(event.entity, 'consultation_amendment')
        self.assertEqual(event.entity_id, str(first.pk))
        self.assertEqual(event.details, {'consultation_id': consultation.pk, 'patient_id': 55})

        response = self.amend(consultation.pk, reason='Segunda enmienda', text='Ampliación')
        self.assertEqual(response.status_code, 201)
        first.refresh_from_db()
        self.assertEqual(first.reason, 'Aclara diagnóstico')
        self.assertEqual(first.text, 'Paciente refiere...')
        self.assertEqual(consultation.amendments.count(), 2)
        self.assertEqual(AuditEvent.objects.filter(action='CONSULTATION_AMENDED').count(), 2)

    def test_amendment_rejected_when_consultation_not_closed(self):
        draft = self.make_consultation(502, 55, self.doctor, status=Consultation.Status.DRAFT)
        self.client.force_authenticate(self.doctor)
        response = self.amend(draft.pk)
        self.assertIn(response.status_code, (400, 409))
        self.assertEqual(response.status_code, 409)
        self.assertEqual(ConsultationAmendment.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.count(), 0)

    def test_amendment_permissions_and_missing_consultation(self):
        consultation = self.make_consultation(503, 55, self.doctor)
        self.client.force_authenticate(self.other_doctor)
        self.assertEqual(self.amend(consultation.pk).status_code, 403)
        for user in (self.admin, self.reception, self.cashier):
            self.client.force_authenticate(user)
            self.assertEqual(self.amend(consultation.pk).status_code, 403)
        anonymous = APIClient()
        self.assertEqual(anonymous.post(
            f'{self.base}consultations/{consultation.pk}/amendments/',
            {'reason': 'Motivo', 'text': 'Texto'},
        ).status_code, 401)
        self.client.force_authenticate(self.doctor)
        self.assertEqual(self.amend(99999).status_code, 404)
        self.assertEqual(ConsultationAmendment.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.count(), 0)

    def test_amendment_validation_errors_are_per_field(self):
        consultation = self.make_consultation(504, 55, self.doctor)
        self.client.force_authenticate(self.doctor)
        response = self.amend(consultation.pk, reason='   ', text='')
        self.assertEqual(response.status_code, 400)
        for field in ('reason', 'text'):
            self.assertIn(field, response.data)
            self.assertIsInstance(response.data[field], list)
        response = self.amend(consultation.pk, reason='Motivo', text='Texto', extra='ignorado')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(ConsultationAmendment.objects.count(), 1)

    def test_history_isolated_by_patient_and_in_stable_order(self):
        now = timezone.now()
        patient_10_first = self.make_consultation(601, 10, self.doctor, created_at=now - timedelta(days=3))
        patient_10_second = self.make_consultation(602, 10, self.other_doctor, created_at=now - timedelta(days=1))
        patient_20 = self.make_consultation(603, 20, self.doctor, created_at=now - timedelta(days=2))

        first_amendment = repo.create_amendment(
            consultation=patient_10_first, author=self.doctor, reason='Primera', text='Texto uno'
        )
        second_amendment = repo.create_amendment(
            consultation=patient_10_first, author=self.doctor, reason='Segunda', text='Texto dos'
        )
        same_time = now - timedelta(days=2, hours=12)
        ConsultationAmendment.objects.filter(pk__in=[first_amendment.pk, second_amendment.pk]).update(
            created_at=same_time
        )
        repo.create_amendment(
            consultation=patient_20, author=self.doctor, reason='Otro paciente', text='No debe aparecer'
        )
        repo.create_amendment(
            consultation=patient_10_second, author=self.other_doctor, reason='Otra fecha', text='Texto tres'
        )

        self.client.force_authenticate(self.doctor)
        response = self.client.get(f'{self.base}patients/10/history/')
        self.assertEqual(response.status_code, 200)
        ids = [item['id'] for item in response.data]
        self.assertEqual(ids, [patient_10_first.pk, patient_10_second.pk])
        self.assertNotIn(patient_20.pk, ids)
        amendments = response.data[0]['amendments']
        self.assertEqual([item['id'] for item in amendments], [first_amendment.pk, second_amendment.pk])
        self.assertEqual([item['reason'] for item in amendments], ['Primera', 'Segunda'])
        self.assertEqual(amendments[0]['author_id'], self.doctor.pk)
        self.assertEqual(len(response.data[1]['amendments']), 1)

        response = self.client.get(f'{self.base}patients/20/history/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [patient_20.pk])

    def test_history_permissions(self):
        patient_10 = self.make_consultation(701, 10, self.doctor)
        patient_30 = self.make_consultation(702, 30, self.other_doctor)

        self.client.force_authenticate(self.doctor)
        self.assertEqual(self.client.get(f'{self.base}patients/10/history/').status_code, 200)
        self.assertEqual(self.client.get(f'{self.base}patients/30/history/').status_code, 403)
        self.assertEqual(self.client.get(f'{self.base}patients/999/history/').status_code, 403)

        self.client.force_authenticate(self.admin)
        response = self.client.get(f'{self.base}patients/10/history/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [patient_10.pk])
        response = self.client.get(f'{self.base}patients/30/history/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [patient_30.pk])

        for user in (self.reception, self.cashier):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(f'{self.base}patients/10/history/').status_code, 403)

        anonymous = APIClient()
        self.assertEqual(anonymous.get(f'{self.base}patients/10/history/').status_code, 401)

    def test_rollback_when_amendment_audit_fails(self):
        consultation = self.make_consultation(801, 55, self.doctor)
        with patch('core.repositories.audit', side_effect=RuntimeError('synthetic audit failure')):
            with self.assertRaises(RuntimeError):
                services.create_amendment(self.doctor, consultation.pk, 'Motivo', 'Texto')
        self.assertEqual(ConsultationAmendment.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.count(), 0)
        consultation.refresh_from_db()
        self.assertEqual(consultation.reason, 'Dolor de cabeza')
        self.assertEqual(consultation.diagnosis, 'Cefalea tensional')


class PrescriptionApiTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.doctor = user_model.objects.create_user(username='doctor', password='Example-password-587!')
        Profile.objects.create(user=self.doctor, role='DOCTOR')
        self.other_doctor = user_model.objects.create_user(username='other', password='Example-password-587!')
        Profile.objects.create(user=self.other_doctor, role='DOCTOR')
        self.admin = user_model.objects.create_user(username='admin', password='Example-password-587!')
        Profile.objects.create(user=self.admin, role='ADMIN')
        self.reception = user_model.objects.create_user(username='reception', password='Example-password-587!')
        Profile.objects.create(user=self.reception, role='RECEPTION')
        self.cashier = user_model.objects.create_user(username='cashier', password='Example-password-587!')
        Profile.objects.create(user=self.cashier, role='CASHIER')
        self.base = '/api/clinica/'

    def make_consultation(self, appointment_id, patient_id, doctor, status=Consultation.Status.CLOSED):
        data = {
            'appointment_id': appointment_id,
            'patient_id': patient_id,
            'doctor_id': doctor.pk,
            'reason': 'Dolor de cabeza',
            'diagnosis': 'Cefalea tensional',
        }
        if status == Consultation.Status.CLOSED:
            data.update(status=Consultation.Status.CLOSED, closed_at=timezone.now())
        return repo.create_consultation(**data)

    def item(self, **overrides):
        data = {
            'medication': 'Paracetamol',
            'dose': '500 mg',
            'frequency': 'Cada 8 horas',
            'administration_route': 'Oral',
            'duration': '3 días',
            'quantity': 3,
        }
        data.update(overrides)
        return data

    def prescribe(self, consultation_pk, items=None):
        payload = {'items': [self.item()] if items is None else items}
        return self.client.post(f'{self.base}consultations/{consultation_pk}/prescriptions/', payload, format='json')

    def test_create_prescription_records_author_date_items_and_audit(self):
        consultation = self.make_consultation(901, 55, self.doctor)
        self.client.force_authenticate(self.doctor)
        response = self.prescribe(consultation.pk)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['consultation_id'], consultation.pk)
        self.assertEqual(response.data['doctor_id'], self.doctor.pk)
        self.assertEqual(response.data['patient_id'], 55)
        self.assertIsNotNone(response.data['created_at'])
        self.assertEqual(len(response.data['items']), 1)
        item_data = response.data['items'][0]
        for field, value in self.item().items():
            self.assertEqual(item_data[field], value)

        prescription = Prescription.objects.get(pk=response.data['id'])
        self.assertEqual(prescription.consultation_id, consultation.pk)
        self.assertEqual(PrescriptionItem.objects.count(), 1)
        self.assertEqual(PrescriptionItem.objects.get().medication, 'Paracetamol')

        event = AuditEvent.objects.get()
        self.assertEqual(event.actor, self.doctor)
        self.assertEqual(event.action, 'PRESCRIPTION_CREATED')
        self.assertEqual(event.entity, 'prescription')
        self.assertEqual(event.entity_id, str(prescription.pk))
        self.assertEqual(
            event.details,
            {'consultation_id': consultation.pk, 'patient_id': 55, 'item_count': 1},
        )

    def test_validation_errors_are_per_field_and_require_items(self):
        consultation = self.make_consultation(902, 55, self.doctor)
        self.client.force_authenticate(self.doctor)

        response = self.client.post(f'{self.base}consultations/{consultation.pk}/prescriptions/', {}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('items', response.data)

        response = self.prescribe(consultation.pk, items=[])
        self.assertEqual(response.status_code, 400)
        self.assertIn('items', response.data)

        response = self.prescribe(consultation.pk, items=[{}])
        self.assertEqual(response.status_code, 400)
        self.assertIsInstance(response.data['items'], list)
        for field in ('medication', 'dose', 'frequency', 'duration', 'quantity'):
            self.assertIn(field, response.data['items'][0])
            self.assertIsInstance(response.data['items'][0][field], list)

        response = self.prescribe(consultation.pk, items=[self.item(
            medication='   ', dose='', frequency='  ', duration='', quantity=0,
        )])
        self.assertEqual(response.status_code, 400)
        for field in ('medication', 'dose', 'frequency', 'duration', 'quantity'):
            self.assertIn(field, response.data['items'][0])
            self.assertIsInstance(response.data['items'][0][field], list)

        self.assertEqual(Prescription.objects.count(), 0)
        self.assertEqual(PrescriptionItem.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.count(), 0)

    def test_only_treating_doctor_can_prescribe_from_closed_consultation(self):
        draft = self.make_consultation(903, 55, self.doctor, status=Consultation.Status.DRAFT)
        foreign = self.make_consultation(904, 56, self.other_doctor)
        own = self.make_consultation(905, 55, self.doctor)
        self.client.force_authenticate(self.doctor)

        response = self.prescribe(draft.pk)
        self.assertIn(response.status_code, (400, 409))
        self.assertEqual(response.status_code, 409)

        response = self.prescribe(foreign.pk)
        self.assertEqual(response.status_code, 403)

        response = self.prescribe(99999)
        self.assertEqual(response.status_code, 404)

        self.assertEqual(Prescription.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.count(), 0)

        response = self.prescribe(own.pk)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Prescription.objects.count(), 1)

    def test_permissions_by_role_and_anonymous(self):
        consultation = self.make_consultation(906, 55, self.doctor)
        self.client.force_authenticate(self.doctor)
        prescription_id = self.prescribe(consultation.pk).data['id']

        self.client.force_authenticate(self.other_doctor)
        self.assertEqual(self.client.get(f'{self.base}prescriptions/{prescription_id}/').status_code, 403)
        response = self.client.get(f'{self.base}prescriptions/', {'consultation_id': consultation.pk})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.prescribe(consultation.pk).status_code, 403)

        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(f'{self.base}prescriptions/{prescription_id}/').status_code, 200)
        self.assertEqual(self.client.get(f'{self.base}prescriptions/').status_code, 200)
        self.assertEqual(self.prescribe(consultation.pk).status_code, 403)

        for user in (self.reception, self.cashier):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.post(
                f'{self.base}consultations/{consultation.pk}/prescriptions/',
                {'items': [self.item()]},
                format='json',
            ).status_code, 403)
            self.assertEqual(self.client.get(f'{self.base}prescriptions/').status_code, 403)
            self.assertEqual(self.client.get(f'{self.base}prescriptions/{prescription_id}/').status_code, 403)

        anonymous = APIClient()
        self.assertEqual(anonymous.post(
            f'{self.base}consultations/{consultation.pk}/prescriptions/',
            {'items': [self.item()]},
            format='json',
        ).status_code, 401)
        self.assertEqual(anonymous.get(f'{self.base}prescriptions/').status_code, 401)
        self.assertEqual(anonymous.get(f'{self.base}prescriptions/{prescription_id}/').status_code, 401)
        self.assertEqual(Prescription.objects.count(), 1)
        self.assertEqual(AuditEvent.objects.count(), 1)

    def test_listing_is_isolated_by_doctor_and_supports_consultation_filter(self):
        own_consultation = self.make_consultation(907, 10, self.doctor)
        own_other_patient = self.make_consultation(908, 11, self.doctor)
        other_consultation = self.make_consultation(909, 20, self.other_doctor)

        self.client.force_authenticate(self.doctor)
        own_id = self.prescribe(own_consultation.pk).data['id']
        second_own_id = self.prescribe(own_other_patient.pk).data['id']
        self.client.force_authenticate(self.other_doctor)
        other_id = self.prescribe(other_consultation.pk).data['id']

        self.client.force_authenticate(self.doctor)
        response = self.client.get(f'{self.base}prescriptions/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [own_id, second_own_id])
        self.assertEqual([item['patient_id'] for item in response.data], [10, 11])

        response = self.client.get(f'{self.base}prescriptions/', {'consultation_id': own_other_patient.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [second_own_id])

        response = self.client.get(f'{self.base}prescriptions/', {'consultation_id': other_consultation.pk})
        self.assertEqual(response.status_code, 403)

        response = self.client.get(f'{self.base}prescriptions/', {'consultation_id': 99999})
        self.assertEqual(response.status_code, 404)

        response = self.client.get(f'{self.base}prescriptions/', {'consultation_id': 'abc'})
        self.assertEqual(response.status_code, 400)
        self.assertIn('consultation_id', response.data)

        self.client.force_authenticate(self.other_doctor)
        response = self.client.get(f'{self.base}prescriptions/')
        self.assertEqual([item['id'] for item in response.data], [other_id])

        self.client.force_authenticate(self.admin)
        response = self.client.get(f'{self.base}prescriptions/')
        self.assertEqual([item['id'] for item in response.data], [own_id, second_own_id, other_id])
        response = self.client.get(f'{self.base}prescriptions/', {'consultation_id': other_consultation.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [other_id])

    def test_rollback_when_prescription_audit_fails(self):
        consultation = self.make_consultation(910, 55, self.doctor)
        with patch('core.repositories.audit', side_effect=RuntimeError('synthetic audit failure')):
            with self.assertRaises(RuntimeError):
                services.create_prescription(self.doctor, consultation.pk, [self.item()])
        self.assertEqual(Prescription.objects.count(), 0)
        self.assertEqual(PrescriptionItem.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.count(), 0)


class MedicalOrderApiTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.doctor = user_model.objects.create_user(
            username='doctor', password='Example-password-587!', first_name='Ana', last_name='Pérez'
        )
        Profile.objects.create(user=self.doctor, role='DOCTOR')
        self.other_doctor = user_model.objects.create_user(username='other', password='Example-password-587!')
        Profile.objects.create(user=self.other_doctor, role='DOCTOR')
        self.admin = user_model.objects.create_user(username='admin', password='Example-password-587!')
        Profile.objects.create(user=self.admin, role='ADMIN')
        self.reception = user_model.objects.create_user(username='reception', password='Example-password-587!')
        Profile.objects.create(user=self.reception, role='RECEPTION')
        self.cashier = user_model.objects.create_user(username='cashier', password='Example-password-587!')
        Profile.objects.create(user=self.cashier, role='CASHIER')
        self.base = '/api/clinica/'

    def make_consultation(self, appointment_id, patient_id, doctor, status=Consultation.Status.CLOSED):
        data = {
            'appointment_id': appointment_id,
            'patient_id': patient_id,
            'doctor_id': doctor.pk,
            'reason': 'Dolor de cabeza',
            'diagnosis': 'Cefalea tensional',
        }
        if status == Consultation.Status.CLOSED:
            data.update(status=Consultation.Status.CLOSED, closed_at=timezone.now())
        return repo.create_consultation(**data)

    def payload(self, **overrides):
        data = {
            'order_type': 'LABORATORIO',
            'description': 'Perfil lipídico',
            'studies': 'Colesterol y triglicéridos',
            'indications': 'Ayuno de 12 horas',
        }
        data.update(overrides)
        return data

    def create_order(self, consultation_pk, data=None):
        return self.client.post(
            f'{self.base}consultations/{consultation_pk}/medical-orders/',
            self.payload() if data is None else data,
            format='json',
        )

    def test_create_order_records_author_date_fields_and_audit(self):
        consultation = self.make_consultation(1101, 55, self.doctor)
        self.client.force_authenticate(self.doctor)
        response = self.create_order(consultation.pk)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['consultation_id'], consultation.pk)
        self.assertEqual(response.data['doctor_id'], self.doctor.pk)
        self.assertEqual(response.data['patient_id'], 55)
        self.assertEqual(response.data['order_type'], 'LABORATORIO')
        self.assertEqual(response.data['description'], 'Perfil lipídico')
        self.assertEqual(response.data['studies'], 'Colesterol y triglicéridos')
        self.assertEqual(response.data['indications'], 'Ayuno de 12 horas')
        self.assertIsNotNone(response.data['created_at'])

        order = MedicalOrder.objects.get(pk=response.data['id'])
        self.assertEqual(order.consultation_id, consultation.pk)
        self.assertEqual(order.order_type, 'LABORATORIO')

        event = AuditEvent.objects.get()
        self.assertEqual(event.actor, self.doctor)
        self.assertEqual(event.action, 'MEDICAL_ORDER_CREATED')
        self.assertEqual(event.entity, 'medical_order')
        self.assertEqual(event.entity_id, str(order.pk))
        self.assertEqual(
            event.details,
            {'consultation_id': consultation.pk, 'patient_id': 55, 'order_type': 'LABORATORIO'},
        )

        detail = self.client.get(f'{self.base}medical-orders/{order.pk}/')
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data['id'], order.pk)

    def test_validation_errors_are_per_field(self):
        consultation = self.make_consultation(1102, 55, self.doctor)
        self.client.force_authenticate(self.doctor)

        response = self.create_order(consultation.pk, {})
        self.assertEqual(response.status_code, 400)
        for field in ('order_type', 'description', 'studies'):
            self.assertIn(field, response.data)
            self.assertIsInstance(response.data[field], list)

        response = self.create_order(
            consultation.pk,
            {'order_type': '   ', 'description': '  ', 'studies': '', 'indications': 'algo'},
        )
        self.assertEqual(response.status_code, 400)
        for field in ('order_type', 'description', 'studies'):
            self.assertIn(field, response.data)
            self.assertIsInstance(response.data[field], list)

        self.assertEqual(MedicalOrder.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.count(), 0)

        response = self.create_order(
            consultation.pk,
            {'order_type': 'IMAGEN', 'description': '', 'studies': 'Radiografía de tórax'},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['studies'], 'Radiografía de tórax')
        self.assertEqual(response.data['indications'], '')

        response = self.create_order(
            consultation.pk,
            {'order_type': 'IMAGEN', 'description': 'Descripción clínica', 'studies': ''},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['description'], 'Descripción clínica')

    def test_rejected_from_draft_foreign_missing_consultation_and_permissions(self):
        draft = self.make_consultation(1103, 55, self.doctor, status=Consultation.Status.DRAFT)
        foreign = self.make_consultation(1104, 56, self.other_doctor)
        own = self.make_consultation(1105, 55, self.doctor)
        self.client.force_authenticate(self.doctor)

        response = self.create_order(draft.pk)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.create_order(foreign.pk).status_code, 403)
        self.assertEqual(self.create_order(99999).status_code, 404)
        self.assertEqual(MedicalOrder.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.count(), 0)

        response = self.create_order(own.pk)
        self.assertEqual(response.status_code, 201)
        order_id = response.data['id']

        self.client.force_authenticate(self.other_doctor)
        self.assertEqual(self.client.get(f'{self.base}medical-orders/{order_id}/').status_code, 403)
        self.assertEqual(self.client.get(f'{self.base}medical-orders/{order_id}/print/').status_code, 403)
        self.assertEqual(
            self.client.get(f'{self.base}medical-orders/', {'consultation_id': own.pk}).status_code, 403
        )
        self.assertEqual(self.create_order(own.pk).status_code, 403)

        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(f'{self.base}medical-orders/{order_id}/').status_code, 200)
        self.assertEqual(self.client.get(f'{self.base}medical-orders/').status_code, 200)
        self.assertEqual(self.client.get(f'{self.base}medical-orders/{order_id}/print/').status_code, 200)
        self.assertEqual(self.create_order(own.pk).status_code, 403)

        for user in (self.reception, self.cashier):
            self.client.force_authenticate(user)
            self.assertEqual(self.create_order(own.pk).status_code, 403)
            self.assertEqual(self.client.get(f'{self.base}medical-orders/').status_code, 403)
            self.assertEqual(self.client.get(f'{self.base}medical-orders/{order_id}/').status_code, 403)
            self.assertEqual(self.client.get(f'{self.base}medical-orders/{order_id}/print/').status_code, 403)

        anonymous = APIClient()
        self.assertEqual(anonymous.post(
            f'{self.base}consultations/{own.pk}/medical-orders/', self.payload(), format='json'
        ).status_code, 401)
        self.assertEqual(anonymous.get(f'{self.base}medical-orders/').status_code, 401)
        self.assertEqual(anonymous.get(f'{self.base}medical-orders/{order_id}/').status_code, 401)
        self.assertEqual(anonymous.get(f'{self.base}medical-orders/{order_id}/print/').status_code, 401)
        self.assertEqual(MedicalOrder.objects.count(), 1)
        self.assertEqual(AuditEvent.objects.count(), 1)

    def test_listing_is_isolated_by_doctor_and_supports_consultation_filter(self):
        own_consultation = self.make_consultation(1106, 10, self.doctor)
        own_other_patient = self.make_consultation(1107, 11, self.doctor)
        other_consultation = self.make_consultation(1108, 20, self.other_doctor)

        self.client.force_authenticate(self.doctor)
        own_id = self.create_order(own_consultation.pk).data['id']
        second_own_id = self.create_order(own_other_patient.pk).data['id']
        self.client.force_authenticate(self.other_doctor)
        other_id = self.create_order(other_consultation.pk).data['id']

        self.client.force_authenticate(self.doctor)
        response = self.client.get(f'{self.base}medical-orders/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [own_id, second_own_id])
        self.assertEqual([item['patient_id'] for item in response.data], [10, 11])

        response = self.client.get(f'{self.base}medical-orders/', {'consultation_id': own_other_patient.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [second_own_id])

        self.assertEqual(
            self.client.get(f'{self.base}medical-orders/', {'consultation_id': other_consultation.pk}).status_code, 403
        )
        self.assertEqual(
            self.client.get(f'{self.base}medical-orders/', {'consultation_id': 99999}).status_code, 404
        )
        response = self.client.get(f'{self.base}medical-orders/', {'consultation_id': 'abc'})
        self.assertEqual(response.status_code, 400)
        self.assertIn('consultation_id', response.data)

        self.client.force_authenticate(self.other_doctor)
        response = self.client.get(f'{self.base}medical-orders/')
        self.assertEqual([item['id'] for item in response.data], [other_id])

        self.client.force_authenticate(self.admin)
        response = self.client.get(f'{self.base}medical-orders/')
        self.assertEqual([item['id'] for item in response.data], [own_id, second_own_id, other_id])
        response = self.client.get(f'{self.base}medical-orders/', {'consultation_id': other_consultation.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [other_id])

    def test_printable_html_contains_expected_data_and_respects_permissions(self):
        consultation = self.make_consultation(1109, 55, self.doctor)
        self.client.force_authenticate(self.doctor)
        order_id = self.create_order(consultation.pk).data['id']
        order = MedicalOrder.objects.get(pk=order_id)

        response = self.client.get(f'{self.base}medical-orders/{order_id}/print/')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response['Content-Type'].startswith('text/html'))
        html = response.content.decode('utf-8')
        self.assertIn('55', html)
        self.assertIn('Ana Pérez', html)
        self.assertIn(timezone.localtime(order.created_at).strftime('%Y-%m-%d'), html)
        self.assertIn('LABORATORIO', html)
        self.assertIn('Perfil lipídico', html)
        self.assertIn('Colesterol y triglicéridos', html)
        self.assertIn('Ayuno de 12 horas', html)

        self.assertEqual(self.client.get(f'{self.base}medical-orders/99999/print/').status_code, 404)

        self.client.force_authenticate(self.other_doctor)
        self.assertEqual(self.client.get(f'{self.base}medical-orders/{order_id}/print/').status_code, 403)

        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(f'{self.base}medical-orders/{order_id}/print/').status_code, 200)

        for user in (self.reception, self.cashier):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(f'{self.base}medical-orders/{order_id}/print/').status_code, 403)

        anonymous = APIClient()
        self.assertEqual(anonymous.get(f'{self.base}medical-orders/{order_id}/print/').status_code, 401)

    def test_rollback_when_order_audit_fails(self):
        consultation = self.make_consultation(1110, 55, self.doctor)
        with patch('core.repositories.audit', side_effect=RuntimeError('synthetic audit failure')):
            with self.assertRaises(RuntimeError):
                services.create_medical_order(
                    self.doctor,
                    consultation.pk,
                    order_type='LABORATORIO',
                    description='Perfil lipídico',
                    studies='Colesterol',
                    indications='Ayuno',
                )
        self.assertEqual(MedicalOrder.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.count(), 0)


class CertificateApiTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.doctor = user_model.objects.create_user(username='doctor', password='Example-password-587!')
        Profile.objects.create(user=self.doctor, role='DOCTOR')
        self.other_doctor = user_model.objects.create_user(username='other', password='Example-password-587!')
        Profile.objects.create(user=self.other_doctor, role='DOCTOR')
        self.admin = user_model.objects.create_user(username='admin', password='Example-password-587!')
        Profile.objects.create(user=self.admin, role='ADMIN')
        self.reception = user_model.objects.create_user(username='reception', password='Example-password-587!')
        Profile.objects.create(user=self.reception, role='RECEPTION')
        self.cashier = user_model.objects.create_user(username='cashier', password='Example-password-587!')
        Profile.objects.create(user=self.cashier, role='CASHIER')
        self.base = '/api/clinica/'

    def make_consultation(self, appointment_id, patient_id, doctor, status=Consultation.Status.CLOSED):
        data = {
            'appointment_id': appointment_id,
            'patient_id': patient_id,
            'doctor_id': doctor.pk,
            'reason': 'Dolor de cabeza',
            'diagnosis': 'Cefalea tensional',
        }
        if status == Consultation.Status.CLOSED:
            data.update(status=Consultation.Status.CLOSED, closed_at=timezone.now())
        return repo.create_consultation(**data)

    def payload(self, **overrides):
        data = {
            'description': 'Reposo por gripe',
            'rest_start_date': '2026-12-19',
            'rest_end_date': '2026-12-22',
        }
        data.update(overrides)
        return data

    def issue(self, consultation_pk, data=None):
        return self.client.post(
            f'{self.base}consultations/{consultation_pk}/certificates/',
            self.payload() if data is None else data,
            format='json',
        )

    def annul(self, certificate_pk, **payload):
        data = {'reason': 'Error en las fechas'}
        data.update(payload)
        return self.client.post(f'{self.base}certificates/{certificate_pk}/annul/', data, format='json')

    def test_create_certificate_records_fields_unique_code_and_audit(self):
        consultation = self.make_consultation(1201, 55, self.doctor)
        self.client.force_authenticate(self.doctor)
        response = self.issue(consultation.pk)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['consultation_id'], consultation.pk)
        self.assertEqual(response.data['doctor_id'], self.doctor.pk)
        self.assertEqual(response.data['patient_id'], 55)
        self.assertEqual(response.data['description'], 'Reposo por gripe')
        self.assertEqual(response.data['rest_start_date'], '2026-12-19')
        self.assertEqual(response.data['rest_end_date'], '2026-12-22')
        self.assertEqual(response.data['status'], Certificate.Status.ISSUED)
        self.assertEqual(response.data['issued_by_id'], self.doctor.pk)
        self.assertIsNotNone(response.data['issued_at'])
        self.assertIsNotNone(response.data['code'])
        self.assertNotEqual(response.data['code'], str(response.data['id']))
        self.assertIsNone(response.data['annulled_at'])
        self.assertEqual(response.data['annulment_reason'], '')

        certificate = Certificate.objects.get(pk=response.data['id'])
        self.assertEqual(certificate.consultation_id, consultation.pk)
        event = AuditEvent.objects.get()
        self.assertEqual(event.actor, self.doctor)
        self.assertEqual(event.action, 'CERTIFICATE_ISSUED')
        self.assertEqual(event.entity, 'certificate')
        self.assertEqual(event.entity_id, str(certificate.pk))
        self.assertEqual(
            event.details,
            {'consultation_id': consultation.pk, 'patient_id': 55, 'code': certificate.code},
        )

        second = self.issue(consultation.pk)
        self.assertEqual(second.status_code, 201)
        self.assertNotEqual(second.data['code'], response.data['code'])
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Certificate.objects.create(
                    consultation=consultation,
                    code=response.data['code'],
                    description='Duplicado',
                    rest_start_date=date(2026, 12, 19),
                    rest_end_date=date(2026, 12, 20),
                    issued_by=self.doctor,
                )

    def test_invalid_rest_range_and_missing_fields_return_400(self):
        consultation = self.make_consultation(1202, 55, self.doctor)
        self.client.force_authenticate(self.doctor)

        response = self.issue(consultation.pk, {})
        self.assertEqual(response.status_code, 400)
        for field in ('description', 'rest_start_date', 'rest_end_date'):
            self.assertIn(field, response.data)
            self.assertIsInstance(response.data[field], list)

        for data in (
            self.payload(rest_start_date='2026-12-22', rest_end_date='2026-12-19'),
            self.payload(rest_start_date='2026-12-19', rest_end_date='2026-12-19'),
        ):
            response = self.issue(consultation.pk, data)
            self.assertEqual(response.status_code, 400)
            self.assertIn('rest_end_date', response.data)
            self.assertIsInstance(response.data['rest_end_date'], list)

        response = self.issue(consultation.pk, self.payload(description='   '))
        self.assertEqual(response.status_code, 400)
        self.assertIn('description', response.data)

        self.assertEqual(Certificate.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.count(), 0)

    def test_rejected_from_draft_foreign_and_missing_consultation(self):
        draft = self.make_consultation(1203, 55, self.doctor, status=Consultation.Status.DRAFT)
        foreign = self.make_consultation(1204, 56, self.other_doctor)
        own = self.make_consultation(1205, 55, self.doctor)
        self.client.force_authenticate(self.doctor)

        self.assertEqual(self.issue(draft.pk).status_code, 409)
        self.assertEqual(self.issue(foreign.pk).status_code, 403)
        self.assertEqual(self.issue(99999).status_code, 404)
        self.assertEqual(Certificate.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.count(), 0)

        self.assertEqual(self.issue(own.pk).status_code, 201)
        self.assertEqual(Certificate.objects.count(), 1)

    def test_annulment_preserves_record_and_rejects_second_annulment(self):
        consultation = self.make_consultation(1206, 55, self.doctor)
        self.client.force_authenticate(self.doctor)
        certificate_id = self.issue(consultation.pk).data['id']

        response = self.annul(certificate_id, reason='  Error en las fechas  ')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], Certificate.Status.VOIDED)
        self.assertEqual(response.data['annulment_reason'], 'Error en las fechas')
        self.assertEqual(response.data['annulled_by_id'], self.doctor.pk)
        self.assertIsNotNone(response.data['annulled_at'])

        certificate = Certificate.objects.get(pk=certificate_id)
        self.assertEqual(certificate.status, Certificate.Status.VOIDED)
        self.assertEqual(certificate.annulment_reason, 'Error en las fechas')
        self.assertEqual(certificate.annulled_by, self.doctor)
        self.assertIsNotNone(certificate.annulled_at)
        self.assertEqual(Certificate.objects.count(), 1)

        response = self.annul(certificate_id, reason='Otra anulación')
        self.assertEqual(response.status_code, 409)
        certificate.refresh_from_db()
        self.assertEqual(certificate.status, Certificate.Status.VOIDED)
        self.assertEqual(certificate.annulment_reason, 'Error en las fechas')
        self.assertEqual(AuditEvent.objects.filter(action='CERTIFICATE_VOIDED').count(), 1)

        response = self.annul(certificate_id, reason='   ')
        self.assertEqual(response.status_code, 400)
        self.assertIn('reason', response.data)

    def test_permissions_by_role_issuer_and_anonymous(self):
        consultation = self.make_consultation(1207, 55, self.doctor)
        self.client.force_authenticate(self.doctor)
        certificate_id = self.issue(consultation.pk).data['id']

        self.client.force_authenticate(self.other_doctor)
        self.assertEqual(self.client.get(f'{self.base}certificates/{certificate_id}/').status_code, 403)
        self.assertEqual(
            self.client.get(f'{self.base}certificates/', {'consultation_id': consultation.pk}).status_code, 403
        )
        self.assertEqual(self.annul(certificate_id).status_code, 403)
        self.assertEqual(self.issue(consultation.pk).status_code, 403)

        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(f'{self.base}certificates/{certificate_id}/').status_code, 200)
        self.assertEqual(self.client.get(f'{self.base}certificates/').status_code, 200)
        self.assertEqual(self.annul(certificate_id).status_code, 403)
        self.assertEqual(self.issue(consultation.pk).status_code, 403)

        for user in (self.reception, self.cashier):
            self.client.force_authenticate(user)
            self.assertEqual(self.issue(consultation.pk).status_code, 403)
            self.assertEqual(self.client.get(f'{self.base}certificates/').status_code, 403)
            self.assertEqual(self.client.get(f'{self.base}certificates/{certificate_id}/').status_code, 403)
            self.assertEqual(self.annul(certificate_id).status_code, 403)

        anonymous = APIClient()
        self.assertEqual(anonymous.post(
            f'{self.base}consultations/{consultation.pk}/certificates/', self.payload(), format='json'
        ).status_code, 401)
        self.assertEqual(anonymous.get(f'{self.base}certificates/').status_code, 401)
        self.assertEqual(anonymous.get(f'{self.base}certificates/{certificate_id}/').status_code, 401)
        self.assertEqual(anonymous.post(
            f'{self.base}certificates/{certificate_id}/annul/', {'reason': 'Motivo'}, format='json'
        ).status_code, 401)

        certificate = Certificate.objects.get(pk=certificate_id)
        self.assertEqual(certificate.status, Certificate.Status.ISSUED)
        self.assertIsNone(certificate.annulled_at)
        self.assertEqual(AuditEvent.objects.count(), 1)

    def test_listing_is_isolated_by_doctor_and_supports_consultation_filter(self):
        own_consultation = self.make_consultation(1208, 10, self.doctor)
        own_other_patient = self.make_consultation(1209, 11, self.doctor)
        other_consultation = self.make_consultation(1210, 20, self.other_doctor)

        self.client.force_authenticate(self.doctor)
        own_id = self.issue(own_consultation.pk).data['id']
        second_own_id = self.issue(own_other_patient.pk).data['id']
        self.client.force_authenticate(self.other_doctor)
        other_id = self.issue(other_consultation.pk).data['id']

        self.client.force_authenticate(self.doctor)
        response = self.client.get(f'{self.base}certificates/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [own_id, second_own_id])
        self.assertEqual([item['patient_id'] for item in response.data], [10, 11])

        response = self.client.get(f'{self.base}certificates/', {'consultation_id': own_other_patient.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [second_own_id])

        self.assertEqual(
            self.client.get(f'{self.base}certificates/', {'consultation_id': other_consultation.pk}).status_code, 403
        )
        self.assertEqual(
            self.client.get(f'{self.base}certificates/', {'consultation_id': 99999}).status_code, 404
        )
        for bad in ('abc', '0'):
            response = self.client.get(f'{self.base}certificates/', {'consultation_id': bad})
            self.assertEqual(response.status_code, 400)
            self.assertIn('consultation_id', response.data)

        self.client.force_authenticate(self.other_doctor)
        response = self.client.get(f'{self.base}certificates/')
        self.assertEqual([item['id'] for item in response.data], [other_id])

        self.client.force_authenticate(self.admin)
        response = self.client.get(f'{self.base}certificates/')
        self.assertEqual([item['id'] for item in response.data], [own_id, second_own_id, other_id])
        response = self.client.get(f'{self.base}certificates/', {'consultation_id': other_consultation.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['id'] for item in response.data], [other_id])

    def test_rollback_when_certificate_audit_fails(self):
        consultation = self.make_consultation(1211, 55, self.doctor)
        with patch('core.repositories.audit', side_effect=RuntimeError('synthetic audit failure')):
            with self.assertRaises(RuntimeError):
                services.create_certificate(
                    self.doctor,
                    consultation.pk,
                    'Reposo por gripe',
                    date(2026, 12, 19),
                    date(2026, 12, 22),
                )
        self.assertEqual(Certificate.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.count(), 0)

        certificate = services.create_certificate(
            self.doctor,
            consultation.pk,
            'Reposo por gripe',
            date(2026, 12, 19),
            date(2026, 12, 22),
        )
        self.assertEqual(AuditEvent.objects.count(), 1)
        with patch('core.repositories.audit', side_effect=RuntimeError('synthetic audit failure')):
            with self.assertRaises(RuntimeError):
                services.annul_certificate(self.doctor, certificate.pk, 'Error en las fechas')
        certificate.refresh_from_db()
        self.assertEqual(certificate.status, Certificate.Status.ISSUED)
        self.assertIsNone(certificate.annulled_by)
        self.assertIsNone(certificate.annulled_at)
        self.assertEqual(certificate.annulment_reason, '')
        self.assertEqual(AuditEvent.objects.count(), 1)


class SeedClinicaDemoCommandTests(TestCase):
    password = 'Example-password-587!'

    def test_seed_command_is_idempotent(self):
        with patch.dict(os.environ, {'DEMO_CLINICA_PASSWORD': self.password}, clear=False):
            call_command('seed_clinica_demo', verbosity=0, stdout=StringIO())
            call_command('seed_clinica_demo', verbosity=0, stdout=StringIO())

        self.assertEqual(get_user_model().objects.count(), 4)
        self.assertEqual(Profile.objects.count(), 4)
        self.assertEqual(
            set(Profile.objects.values_list('role', flat=True)),
            {'DOCTOR', 'ADMIN', 'RECEPTION', 'CASHIER'},
        )
        self.assertTrue(get_user_model().objects.get(username='medico.demo').check_password(self.password))
        consultation = Consultation.objects.get()
        self.assertEqual(consultation.status, Consultation.Status.CLOSED)
        self.assertEqual(consultation.appointment_record.pk, consultation.appointment_id)
        self.assertEqual(consultation.patient_record.pk, consultation.patient_id)
        self.assertEqual(consultation.appointment_record.estado, 'ATENDIDA')
        self.assertEqual(consultation.clinician_record.usuario_id, consultation.doctor_id)
        self.assertEqual(Consultation.objects.count(), 1)
        self.assertEqual(ConsultationAmendment.objects.count(), 1)
        self.assertEqual(Prescription.objects.count(), 1)
        self.assertEqual(PrescriptionItem.objects.count(), 1)
        self.assertEqual(MedicalOrder.objects.count(), 1)
        self.assertEqual(Certificate.objects.count(), 1)

    def test_seed_command_requires_password(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(CommandError):
                call_command('seed_clinica_demo', verbosity=0, stdout=StringIO())
        self.assertEqual(Consultation.objects.count(), 0)
