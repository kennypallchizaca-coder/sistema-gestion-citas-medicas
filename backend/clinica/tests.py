from datetime import date
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase
from core.models import AuditEvent, Profile
from . import integrations, repositories as repo, services
from .models import Certificate, Consultation


class ConsultationModelTests(TestCase):
    def test_create_and_query_consultation(self):
        created = repo.create_consultation(appointment_id=1001, patient_id=10, doctor_id=20, reason='Dolor torácico')
        found = repo.consultation_by_id(created.pk)
        self.assertEqual(found.appointment_id, 1001)
        self.assertEqual(found.patient_id, 10)
        self.assertEqual(found.doctor_id, 20)
        self.assertEqual(found.status, Consultation.Status.DRAFT)
        self.assertEqual(list(repo.patient_history(10)), [found])

    def test_one_consultation_per_appointment(self):
        repo.create_consultation(appointment_id=2001, patient_id=1, doctor_id=2)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                repo.create_consultation(appointment_id=2001, patient_id=1, doctor_id=2)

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
        self.assertEqual(repo.consultation_by_appointment(3002), closed)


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


class IntegrationTests(TestCase):
    def test_missing_external_app_reports_clear_error(self):
        with self.assertRaisesMessage(integrations.IntegrationError, "La app 'agenda' no está instalada"):
            integrations.get_appointment(1)


class FakeAppointment:
    def __init__(self, pk=101, patient_id=55, doctor_id=1, status='PROGRAMADA'):
        self.pk = pk
        self.id = pk
        self.patient_id = patient_id
        self.doctor_id = doctor_id
        self.status = status
        self.save_calls = 0

    def save(self, update_fields=None):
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
        data = {'reason': 'Dolor de cabeza', 'diagnosis': 'Cefalea tensional'}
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
                services.close_consultation(self.doctor, consultation.pk, 'Motivo', 'Diagnóstico')
        consultation.refresh_from_db()
        self.assertEqual(consultation.status, Consultation.Status.DRAFT)
        self.assertIsNone(consultation.closed_at)
        self.assertEqual(self.appointment.status, 'PROGRAMADA')
        self.assertEqual(AuditEvent.objects.count(), 0)

    def test_rollback_when_appointment_update_fails(self):
        consultation = Consultation.objects.get(pk=self.create_draft().data['id'])
        with patch('clinica.integrations.mark_appointment_attended', side_effect=RuntimeError('synthetic agenda failure')):
            with self.assertRaises(RuntimeError):
                services.close_consultation(self.doctor, consultation.pk, 'Motivo', 'Diagnóstico')
        consultation.refresh_from_db()
        self.assertEqual(consultation.status, Consultation.Status.DRAFT)
        self.assertIsNone(consultation.closed_at)
        self.assertEqual(self.appointment.status, 'PROGRAMADA')
        self.assertEqual(AuditEvent.objects.count(), 0)
